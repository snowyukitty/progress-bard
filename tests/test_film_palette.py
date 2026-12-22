"""film_palette: OKLCH maths, hue voting, and the neighbour rules."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
import film_palette as fp  # noqa: E402


def job(colours, tmp):
    """A fake job: one solid frame per chapter, chapters 10 s each."""
    root = Path(tmp)
    (root/"frames").mkdir()
    samples, chapters = [], []
    for i, c in enumerate(colours):
        Image.new("RGB", (64, 36), c).save(root/"frames"/f"{i}.png")
        samples.append({"time": 10*i + 5, "file": f"frames/{i}.png"})
        chapters.append({"start": 10*i, "title": f"C{i}"})
    (root/"manifest.json").write_text(json.dumps({"samples": samples}), encoding="utf8")
    (root/"project.json").write_text(json.dumps({"duration": 10*len(colours), "chapters": chapters}), encoding="utf8")
    return root


class FilmPalette(unittest.TestCase):
    def test_grey_has_no_hue_and_white_is_white(self):
        self.assertEqual(fp.oklch_to_hex(1.0, 0, 0), "#FFFFFF")
        grey = fp.oklch_to_hex(0.6, 0, 0)
        self.assertTrue(grey[1:3] == grey[3:5] == grey[5:7])

    def test_hue_round_trip(self):
        for h in (30, 140, 265):
            hexc = fp.oklch_to_hex(0.75, 0.1, h)
            rgb = [int(hexc[j:j+2], 16) for j in (1, 3, 5)]
            self.assertLess(abs((fp.srgb_to_oklch_hue(rgb) - h + 180) % 360 - 180), 2.5)

    def test_each_chapter_takes_its_own_colour(self):
        with tempfile.TemporaryDirectory() as tmp:
            colours, rows = fp.palette(job(["#D04010", "#1040D0", "#20A040"], tmp))
        hues = [r["hue"] for r in rows]
        self.assertTrue(20 < hues[0] < 60)      # red-orange
        self.assertTrue(240 < hues[1] < 280)    # blue
        self.assertTrue(130 < hues[2] < 160)    # green
        self.assertEqual(len(set(colours)), 3)

    def test_grey_chapter_stays_neutral(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, rows = fp.palette(job(["#808080", "#D04010"], tmp))
        self.assertIsNone(rows[0]["hue"])

    def test_neighbours_of_one_family_are_pushed_apart(self):
        with tempfile.TemporaryDirectory() as tmp:
            colours, rows = fp.palette(job(["#C07030", "#C47234", "#C07030"], tmp))
        self.assertNotEqual(colours[0], colours[1])
        self.assertNotEqual(colours[1], colours[2])
        self.assertTrue(all(abs(r["nudge"]) <= 25 for r in rows))


if __name__ == "__main__":
    unittest.main()
