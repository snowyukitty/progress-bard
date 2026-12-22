"""0.9 strip parts: the 0.8.1 output is unchanged, palettes stay legible, riders keep their contract."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"scripts"), str(ROOT/"commission")]
import sprites  # noqa: E402
import title_strip as ts  # noqa: E402
from score import Score  # noqa: E402
from strip_parts import common, palettes, riders  # noqa: E402

LAST_TRAIN = ROOT/"examples"/"last-train.json"
CAT = ROOT/"examples"/"riders"/"cat.txt"


def luminance(hexc):
    c = [int(hexc[j:j+2], 16)/255 for j in (1, 3, 5)]
    c = [x/12.92 if x <= 0.04045 else ((x + 0.055)/1.055)**2.4 for x in c]
    return 0.2126*c[0] + 0.7152*c[1] + 0.0722*c[2]


def over(top, bottom, alpha):
    return "#" + "".join(f"{round(int(top[j:j+2], 16)*alpha + int(bottom[j:j+2], 16)*(1 - alpha)):02X}"
                         for j in (1, 3, 5))


def contrast(a, b):
    lo, hi = sorted((luminance(a), luminance(b)))
    return (hi + 0.05)/(lo + 0.05)


def worst(spec, ink, alpha_key):
    """Lowest contrast of a label ink on a chapter colour, over black, grey and white footage."""
    out = 99
    for colour in spec["colours"]:
        for footage in ("#000000", "#808080", "#FFFFFF"):
            ground = over(spec["ground"], footage, spec["ground_opacity"])
            out = min(out, contrast(spec[ink], over(colour, ground, spec[alpha_key])))
    return out


def project():
    return json.loads(LAST_TRAIN.read_text(encoding="utf8"))


class Legacy(unittest.TestCase):
    def test_default_scene_is_the_committed_baseline(self):
        baseline = (ROOT/"commission"/"baseline"/"title-strip.json").read_text(encoding="utf8")
        self.assertEqual(json.dumps(ts.scene(), ensure_ascii=False, indent=1) + "\n", baseline)

    def test_every_0_8_1_call_is_unchanged(self):
        # Digest of every 0.8.1 call (both styles, all name modes, riders, gestures, edges, palettes),
        # taken before 0.9 touched the generator. Re-taken once on 22 December 2026, when the plate
        # scene's prose note lost its credit line; restoring that line restores the earlier digest.
        h = hashlib.sha256()
        for place in ("top", "bottom"):
            for style, modes in (("blocks", ("inside", "none")), ("plate", ("inside", "current"))):
                for names in modes:
                    for rider in ("crab", "none"):
                        for gesture, at in (("none", ()), ("score", (3, 9)), ("lamp", (2,))):
                            if style == "blocks" and gesture != "none":
                                continue
                            for palette in (None, ["#112233", "#445566"]):
                                doc = ts.scene(palette, place, style, names, rider, None, 7, "#211D1B", "#665E56",
                                               gesture, at)
                                h.update(json.dumps(doc, ensure_ascii=False, indent=1).encode())
        self.assertEqual(h.hexdigest(), "dbbbecb351f042e48c8b5a23fbcc39b798a3e75e60047ff0598370a8d3da54a5")


class Palettes(unittest.TestCase):
    def test_families_resolve_and_neighbours_differ(self):
        for name in palettes.FAMILIES:
            spec = palettes.resolve(name)
            colours = spec["colours"]
            self.assertGreaterEqual(len(colours), 6, name)
            for a, b in zip(colours, colours[1:] + colours[:1]):
                self.assertNotEqual(a, b, name)
            for key in ("ground", "needle", "ink", "paper", "halo"):
                self.assertRegex(spec[key], r"^#[0-9A-F]{6}$", (name, key))
        with self.assertRaises(ValueError):
            palettes.resolve("nope")
        with self.assertRaises(ValueError):
            palettes.resolve("film")

    def test_played_names_are_at_least_as_legible_as_0_8_1(self):
        # Dark ink on played colour, over black, grey and white footage: the 0.8.1 colours are the floor
        # (3.58:1 at their worst), and every new family must stay above 4:1.
        floor = worst(palettes.resolve("original"), "ink", "played")
        for name in palettes.FAMILIES:
            self.assertGreaterEqual(worst(palettes.resolve(name), "ink", "played"), max(floor, 4.0 if name != "original"
                                                                                         else 0), name)

    def test_unplayed_names_are_no_worse_than_0_8_1(self):
        floor = worst(palettes.resolve("original"), "paper", "dim")
        for name in palettes.FAMILIES:
            self.assertGreaterEqual(worst(palettes.resolve(name), "paper", "dim"), floor - 1e-9, name)

    def test_a_named_palette_restyles_the_classic_strip(self):
        doc = ts.scene(spec=palettes.resolve("vellum"))
        text = json.dumps(doc)
        self.assertIn("#F5EFE4", text)       # the vellum ground
        self.assertNotIn("#0B0C10", text)    # not the 0.8.1 ground
        frame, _, warnings = Score(project(), doc).frame(7.0, 640, 360)
        self.assertEqual(warnings, [])


class Sprites(unittest.TestCase):
    def test_rectangles_cover_exactly(self):
        grids = [r[2] for r in riders.BUILT_IN.values()] + [r[3] for r in riders.BUILT_IN.values()]
        for grid in grids:
            for ink, cells in sprites.cells(grid).items():
                covered = set()
                for x, y, w, h in sprites.rects(cells):
                    block = {(x + i, y + j) for i in range(w) for j in range(h)}
                    self.assertFalse(block & covered)
                    covered |= block
                self.assertEqual(covered, cells, ink)


class Riders(unittest.TestCase):
    def scene(self, rider, **kw):
        return ts.scene(None, "top", "blocks", "inside", rider, spec=palettes.resolve("risograph"), **kw)

    def test_every_rider_renders_within_budget(self):
        for rider in riders.NAMES + [str(CAT)]:
            for place in ("top", "bottom"):
                doc = ts.scene(None, place, "blocks", "inside", rider, spec=palettes.resolve("pastel"))
                layers = riders.build(rider, ["#FFFFFF"], common.frame(), "by", "by+bh", "1")
                self.assertLessEqual(len(layers), riders.MAX_LAYERS, rider)
                self.assertTrue(common.budget(doc, 40)["fits"], rider)
                score = Score(project(), doc)
                for t in (0.0, 11.5, 11.61, 23.9):
                    frame, _, warnings = score.frame(t, 640, 360)
                    self.assertEqual(warnings, [], (rider, place, t))

    def bbox(self, doc, t, size=(1000, 600)):
        """The rider's pixels: the difference between the scene and the same scene with rider none."""
        from PIL import ImageChops
        on = Score(project(), doc).frame(t, *size)[0]
        off_doc = json.loads(json.dumps(doc))
        off_doc["controls"]["rider"]["value"] = "none"
        off = Score(project(), off_doc).frame(t, *size)[0]
        return ImageChops.difference(on, off).getbbox()

    def test_riders_stand_beside_the_strip_at_the_playhead(self):
        p = project()
        d = p["duration"]
        for rider in riders.NAMES:
            for place in ("top", "bottom"):
                doc = ts.scene(None, place, "blocks", "inside", rider, spec=palettes.resolve("neon"))
                for t in (5.0, 0.5*d, d - 0.6):
                    box = self.bbox(doc, t)
                    self.assertIsNotNone(box, (rider, place, t))
                    x0, y0, x1, y1 = box
                    self.assertLessEqual(x0, 1000*t/d + 2, (rider, t))
                    self.assertGreaterEqual(x1, 1000*t/d - 2, (rider, t))
                    self.assertLessEqual(x1 - x0, 28, rider)
                    if place == "top":
                        self.assertGreaterEqual(y0, 16, (rider, "covers the strip"))
                    else:
                        self.assertLessEqual(y1, 600 - 16, (rider, "covers the strip"))

    def test_a_rider_takes_the_current_chapters_colour(self):
        from PIL import ImageChops
        p = project()
        colours = palettes.resolve("risograph")["colours"]
        doc = self.scene("loaf")
        for k in (0, 3):
            t = (p["chapters"][k]["start"] + p["chapters"][k + 1]["start"])/2 + 0.3   # walking, past the gesture
            box = self.bbox(doc, t)
            on = Score(p, doc).frame(t, 1000, 600)[0].crop(box).convert("RGB")
            want = tuple(int(colours[k % len(colours)][j:j+2], 16) for j in (1, 3, 5))
            self.assertIn(want, [c for _, c in on.getcolors(4096)], k)

    def test_quiet_keeps_the_rider_still(self):
        p = project()
        p["reducedMotion"] = True
        for rider in riders.BUILT_IN:
            doc = self.scene(rider)
            starts = [c["start"] for c in p["chapters"]]
            t = starts[2]
            a = Score(p, doc).frame(t + 0.01, 1000, 600)[0].crop((0, 16, 1000, 60))
            b = Score(p, doc).frame(t + 0.25, 1000, 600)[0].crop((0, 16, 1000, 60))
            # Same shape at the cut and mid-gesture (only the playhead moved a little).
            self.assertEqual(a.getbbox()[3] - a.getbbox()[1], b.getbbox()[3] - b.getbbox()[1], rider)

    def test_review_round_1(self):
        """Regressions found by an independent review (22 December 2026)."""
        from PIL import ImageChops
        p = project()
        # F-01: the plate style draws the rider it names, not the crab.
        loaf = ts.scene(style="plate", rider="loaf")
        crab = ts.scene(style="plate", rider="crab")
        a = Score(p, loaf).frame(7.0, 1000, 600)[0]
        b = Score(p, crab).frame(7.0, 1000, 600)[0]
        self.assertIsNotNone(ImageChops.difference(a, b).getbbox())
        self.assertEqual(loaf["controls"]["rider"]["value"], "loaf")
        # F-02: a flash row outside the body is empty once the gesture is over.
        doc = self.scene("tram")
        t = (p["chapters"][3]["start"] + p["chapters"][4]["start"])/2 + 0.3
        box = self.bbox(doc, t)
        off = json.loads(json.dumps(doc))
        flash_only = [l for l in doc["layers"] if "flash" in str(l.get("when", ""))]
        self.assertTrue(flash_only)
        off["layers"] = [l for l in doc["layers"] if l not in flash_only]
        self.assertIsNone(ImageChops.difference(Score(p, doc).frame(t, 1000, 600)[0],
                                                Score(p, off).frame(t, 1000, 600)[0]).getbbox())
        self.assertIsNotNone(box)
        # F-03: an unknown rider is a clear error, not a traceback from the file system.
        with self.assertRaises(ValueError):
            ts.scene(rider="train")
        # F-04: rider none on a new skin keeps a working crab switch; a creator rider may not be "none".
        from strip_parts import skins
        for skin in skins.SKINS:
            doc = ts.scene(None, "top", "blocks", "inside", "none", skin=skin, spec=palettes.resolve("pastel"))
            self.assertEqual(doc["controls"]["rider"]["options"], ["none", "crab"])
            on = json.loads(json.dumps(doc))
            on["controls"]["rider"]["value"] = "crab"
            diff = ImageChops.difference(Score(p, doc).frame(7.0, 1000, 600)[0],
                                         Score(p, on).frame(7.0, 1000, 600)[0]).getbbox()
            self.assertIsNotNone(diff, skin)
        with tempfile.TemporaryDirectory() as tmp:
            named = Path(tmp)/"x.txt"
            named.write_text("name: none\nCC\n", encoding="utf8")
            with self.assertRaises(ValueError):
                ts.scene(rider=str(named))
            # F-05: too many separate chapter-coloured areas are refused at generation time.
            dots = Path(tmp)/"dots.txt"
            dots.write_text("\n".join(["C.C.C.C.C.C.C.C."] * 2 + ["................"] + ["C.C.C.C.C.C.C.C."]),
                            encoding="utf8")
            with self.assertRaises(ValueError):
                ts.scene(rider=str(dots))

    def test_a_creators_rider_file(self):
        name, gesture, a, b = riders.read_rider(CAT)
        self.assertEqual((name, gesture), ("cat", "spring"))
        self.assertEqual(len(a), len(b))
        doc = ts.scene(rider=str(CAT))
        self.assertEqual(doc["controls"]["rider"]["options"], ["cat", "none"])
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp)/"bad.txt"
            bad.write_text("name: x\nCCX\n", encoding="utf8")
            with self.assertRaises(ValueError):
                ts.scene(rider=str(bad))
            big = Path(tmp)/"big.txt"
            big.write_text("\n".join(["C"*17]*3), encoding="utf8")
            with self.assertRaises(ValueError):
                ts.scene(rider=str(big))
            dull = Path(tmp)/"dull.txt"
            dull.write_text("gesture: spin\nCC\n", encoding="utf8")
            with self.assertRaises(ValueError):
                ts.scene(rider=str(dull))


class Dense(unittest.TestCase):
    """A film with many chapters: the hardest case for budgets and for the cut (contract P4/P5)."""

    @staticmethod
    def film(count=40, duration=60.0):
        return {"duration": duration, "chapters": [{"start": duration*i/count, "title": f"Part {i + 1}"}
                                                   for i in range(count)]}

    def test_every_skin_and_rider_fits_with_a_colour_per_chapter(self):
        from strip_parts import skins
        colours = [palettes.FAMILIES["transit"]["colours"][i % 10] for i in range(40)]   # like --palette film
        spec = palettes.resolve("transit", custom=colours)
        for skin in ["classic", *skins.SKINS]:
            for rider in riders.NAMES + [str(CAT)]:
                for names in ("inside", "none"):
                    doc = ts.scene(None, "top", "blocks", names, rider, skin=skin, spec=spec)
                    Score(self.film(), doc)   # raises when the scene is too expensive

    def test_a_narrow_strip_with_a_rider_keeps_the_contract(self):
        from contract import check
        for skin, rider in (("classic", "lantern"), ("pixel", "tram")):
            doc = ts.scene(None, "top", "blocks", "none", rider, skin=skin, spec=palettes.resolve("neon"))
            report = check(Score(self.film(), doc), 640, 360, "24")
            self.assertTrue(report["passed"], (skin, rider, {k: report[k]["passed"] for k in
                                                             ("P1_track", "P2_position", "P3_chapters",
                                                              "P4_cut", "P5_phone")}))


if __name__ == "__main__":
    unittest.main()
