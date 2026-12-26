"""Version 2 polygons fill by area coverage with the nonzero rule, like the browser desk (issue #2).

    python -B tests/test_polygon_fill.py
"""
import sys
import unittest
from pathlib import Path

import json

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"commission"))
from score import BlendDraw, Score, _polygon_coverage  # noqa: E402

PROJECT = json.loads((ROOT/"examples"/"last-train.json").read_text(encoding="utf8"))


def cover(points, w=20, h=12, **kw):
    """Coverage of `points` as a full h x w array."""
    out = np.zeros((h, w))
    for x0, y0, c in _polygon_coverage(points, w, h, **kw):
        out[y0:y0+c.shape[0], x0:x0+c.shape[1]] = c
    return out


def inside_share(points, xs, ys, per=1):
    """Share of sample points inside the outline (nonzero rule) per pixel, from `per` x `per` samples
    a pixel given in sample units: a brute-force reference."""
    points = [(x*per, y*per) for x, y in points]
    X, Y = np.meshgrid(xs, ys)
    wind = np.zeros(X.shape)
    for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1]):
        up = (y0 <= Y) & (Y < y1)
        down = (y1 <= Y) & (Y < y0)
        with np.errstate(divide="ignore", invalid="ignore"):
            cross = x0 + (Y - y0)*(x1 - x0)/(y1 - y0)
        wind += np.where(up & (X < cross), 1, 0) - np.where(down & (X < cross), 1, 0)
    inside = (wind != 0).astype(float)
    h, w = inside.shape[0]//per, inside.shape[1]//per
    return inside.reshape(h, per, w, per).mean(axis=(1, 3))


def draws_nothing(points, w=20, h=12):
    return not list(_polygon_coverage(points, w, h))


def rect(x0, y0, x1, y1, clockwise=True):
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return pts if clockwise else pts[::-1]


class Coverage(unittest.TestCase):
    def test_whole_pixel_rectangle_covers_what_a_box_covers(self):
        # ImageDraw.polygon filled columns 2..8 and rows 3..7; a box of this size covers 2..7 and 3..6.
        expected = np.zeros((12, 20))
        expected[3:7, 2:8] = 1
        for clockwise in (True, False):
            np.testing.assert_array_equal(cover(rect(2, 3, 8, 7, clockwise)), expected)

    def test_half_pixel_edges_cover_half(self):
        c = cover(rect(2.5, 3, 5, 4))
        self.assertAlmostEqual(c[3, 2], 0.5)
        self.assertEqual(c[3, 3], 1)
        self.assertEqual(c[3, 5], 0)
        c = cover(rect(2, 3.5, 5, 5))
        self.assertAlmostEqual(c[3, 3], 0.5)
        self.assertEqual(c[4, 3], 1)

    def test_a_line_thinner_than_a_pixel_does_not_vanish(self):
        # The 4K case from review: 0.96 px tall, between rows, still carries its area.
        c = cover(rect(1, 11.52 - 8, 19, 12.48 - 8))
        self.assertAlmostEqual(c[:, 5].sum(), 1.0, delta=0.05)
        self.assertGreater(c[3, 5], 0.4)
        self.assertGreater(c[4, 5], 0.4)

    def test_a_line_between_two_scanlines_keeps_its_exact_area(self):
        # Review round 2: 0.24 px tall; sampling between scanlines once lost all of it.
        for top in (2.88, 2.9, 2.95, 3.01, 3.4):
            c = cover(rect(1, top, 19, top + 0.24))
            self.assertAlmostEqual(c[:, 10].sum(), 0.24, places=9, msg=f"top={top}")

    def test_coverage_is_exact_for_slanted_thin_shapes(self):
        # A parallelogram 0.1 px tall drifting across rows: its area is width x height.
        c = cover([(2, 3.03), (18, 5.93), (18, 6.03), (2, 3.13)])
        self.assertAlmostEqual(c.sum(), 16*0.1, places=6)

    def test_every_pixel_matches_a_fine_reference(self):
        # Random star-shaped outlines against 64 x 64 point samples per pixel.
        rng = np.random.default_rng(7)
        for _ in range(12):
            k = int(rng.integers(3, 8))
            ang = np.sort(rng.uniform(0, 2*np.pi, k))
            rad = rng.uniform(1.5, 5.5, k)
            pts = list(zip(8 + rad*np.cos(ang) + rng.uniform(-.3, .3), 6 + rad*np.sin(ang)))
            c = cover(pts, 16, 12)
            ref = inside_share(pts, np.arange(16*64) + 0.5, np.arange(12*64) + 0.5, 64)
            worst = np.unravel_index(np.abs(c - ref).argmax(), c.shape)
            self.assertLess(abs(c - ref)[worst], 0.03, msg=f"pixel {worst[::-1]} for {pts}")

    def test_a_slanted_thin_divider_has_no_gaps(self):
        # Review round 3: a 0.192 px line rising 0.96 px across 960 px; midpoint bands left 58 px empty.
        pts = [(0, 2.88), (960, 3.84), (960, 4.032), (0, 3.072)]
        c = cover(pts, 960, 8)
        cols = c.sum(axis=0)
        self.assertLess(abs(cols[1:-1] - 0.192).max(), 1e-6)

    def test_blocks_join_without_seams(self):
        whole = cover([(1, 0.3), (19, 2.6), (17, 11.7), (2, 9.2)])
        split = cover([(1, 0.3), (19, 2.6), (17, 11.7), (2, 9.2)], block=3)
        np.testing.assert_allclose(split, whole, atol=1e-12)

    def test_triangle_area_is_kept(self):
        c = cover([(0, 0), (16, 0), (0, 8)], 20, 12)
        self.assertAlmostEqual(c.sum(), 64, delta=0.5)

    def test_zero_area_and_degenerate_shapes_draw_nothing(self):
        for pts in ([(2, 3), (9, 3), (14, 3)], [(2, 3), (2, 9), (2, 3)], [(4, 4), (4, 4), (4, 4)]):
            self.assertTrue(draws_nothing(pts))

    def test_off_image_parts_are_clipped_and_off_image_shapes_skipped(self):
        c = cover(rect(-5, -5, 3, 2))
        self.assertEqual(c[:2, :3].min(), 1)
        self.assertEqual(c.sum(), 6)
        self.assertTrue(draws_nothing(rect(25, 2, 30, 5)))
        # A shape that encloses the whole image covers all of it.
        self.assertEqual(cover(rect(-10, -10, 40, 40)).min(), 1)

    def test_nonzero_rule_same_direction_overlap_fills_once(self):
        # Two loops in the same direction, joined: the overlap stays covered once (not 2, not 0).
        pts = [(2, 2), (10, 2), (10, 8), (2, 8), (2, 2), (6, 4), (14, 4), (14, 10), (6, 10), (6, 4)]
        c = cover(pts)
        self.assertEqual(c[5, 8], 1)
        self.assertEqual(c[3, 3], 1)
        self.assertEqual(c[9, 12], 1)
        self.assertEqual(c.max(), 1)

    def test_nonzero_rule_reverse_loop_cuts_a_hole(self):
        outer = rect(1, 1, 15, 11)
        inner = rect(5, 4, 10, 8, clockwise=False)
        c = cover(outer + [outer[0]] + inner + [inner[0]])
        self.assertEqual(c[6, 7], 0)
        self.assertEqual(c[2, 2], 1)

    def test_self_intersecting_bow_tie(self):
        c = cover([(0, 0), (12, 8), (12, 0), (0, 8)], 20, 12)
        self.assertGreater(c[4, 1], 0)      # left wing
        self.assertGreater(c[4, 11], 0)     # right wing
        self.assertAlmostEqual(c[1, 6], 0)  # above the crossing


class Painting(unittest.TestCase):
    def test_opaque_fill_replaces_fully_covered_pixels(self):
        im = Image.new("RGBA", (20, 12), (10, 20, 30, 90))
        BlendDraw(im).polygon(rect(2, 3, 8, 7), fill=(200, 100, 50, 255))
        self.assertEqual(im.getpixel((4, 4)), (200, 100, 50, 255))
        self.assertEqual(im.getpixel((8, 4)), (10, 20, 30, 90))
        self.assertEqual(im.getpixel((4, 7)), (10, 20, 30, 90))

    def test_translucent_fills_blend_over_each_other(self):
        im = Image.new("RGBA", (20, 12))
        d = BlendDraw(im)
        d.polygon(rect(0, 0, 10, 10), fill=(255, 0, 0, 128))
        d.polygon(rect(5, 0, 15, 10), fill=(255, 0, 0, 128))
        one, two = im.getpixel((2, 2))[3], im.getpixel((7, 2))[3]
        self.assertEqual(one, 128)
        self.assertGreater(two, 180)        # 1-(1-0.5)^2 = 0.75

    def test_edge_pixels_blend_by_coverage(self):
        im = Image.new("RGBA", (20, 12))
        BlendDraw(im).polygon(rect(2.5, 3, 6, 5), fill=(0, 0, 255, 255))
        self.assertAlmostEqual(im.getpixel((2, 3))[3], 128, delta=1)


class Frames(unittest.TestCase):
    def test_a_thin_divider_survives_at_4k_wherever_it_sits(self):
        # Review case: 3840 x 2160, band 200 (aa=1, 3.84 px per unit). A divider 0.25 units tall is
        # 0.96 px; rounding its corners made both edges land on one row and it vanished.
        for top in (3.0, 3.1, 3.13, 3.2, 3.37):
            scene = {"version": 2, "edge": "top", "band": 200, "layers": [{
                "draw": "polygon", "points": [[10, top], [990, top], [990, top + 0.25], [10, top + 0.25]],
                "color": "#FFFFFF"}]}
            img, _, _ = Score(PROJECT, scene).frame(1.0, 3840, 2160)
            alpha = np.asarray(img)[:, 1920, 3].astype(float)/255
            self.assertAlmostEqual(alpha.sum(), 0.96, delta=0.01, msg=f"top={top}")

    def test_a_thin_divider_at_480_px_is_visible_in_every_frame(self):
        # Review round 2: 480 x 270, band 200 (aa=2, 0.96 px per unit); 0.25 units is 0.12 px.
        for top in (3.0, 3.02, 3.13, 3.5):
            scene = {"version": 2, "edge": "top", "band": 200, "layers": [{
                "draw": "polygon", "points": [[10, top], [990, top], [990, top + 0.25], [10, top + 0.25]],
                "color": "#FFFFFF"}]}
            img, _, _ = Score(PROJECT, scene).frame(1.0, 480, 270)
            alpha = np.asarray(img)[:, 240, 3].astype(float)/255
            self.assertAlmostEqual(alpha.sum(), 0.12, delta=0.01, msg=f"top={top}")

    def test_a_slanted_divider_at_480_px_has_no_gaps(self):
        # Review round 3: rises 1 unit across the frame, 0.2 units tall (0.096 output px); 28 columns went clear.
        for shift in (0.0, 0.06):
            scene = {"version": 2, "edge": "top", "band": 200, "layers": [{
                "draw": "polygon", "color": "#FFFFFF",
                "points": [[0, 3 + shift], [1000, 4 + shift], [1000, 4.2 + shift], [0, 3.2 + shift]]}]}
            img, _, _ = Score(PROJECT, scene).frame(1.0, 480, 270)
            cols = np.asarray(img)[:, 2:-2, 3].astype(float).sum(axis=0)/255
            self.assertLess(abs(cols - 0.096).max(), 0.01, msg=f"shift={shift}")

    def test_version_1_polygons_still_use_imagedraw(self):
        scene = {"version": 1, "edge": "top", "band": 60, "layers": [{
            "draw": "polygon", "points": [[100, 2], [300, 2], [300, 6], [100, 6]], "color": "#FFFFFF"}]}
        img, _, _ = Score(PROJECT, scene).frame(1.0, 1000, 600)
        rows = np.nonzero(np.asarray(img)[:, 200, 3])[0]
        # 1000 px wide, aa 2: ImageDraw fills rows 4..12 at 2x, so 2..6 after the 2x2 average.
        self.assertEqual((rows.min(), rows.max()), (2, 6))


if __name__ == "__main__":
    unittest.main()
