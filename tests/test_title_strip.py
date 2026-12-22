"""Title Strip: every style and mode renders, names stay legible, bar labels come first, the name-mode rule."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
sys.path.insert(0, str(ROOT/"commission"))
import bar_labels  # noqa: E402
import film_palette  # noqa: E402
import title_strip as ts  # noqa: E402
from score import Score  # noqa: E402

LAST_TRAIN = ROOT/"examples"/"last-train.json"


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


def project():
    return json.loads(LAST_TRAIN.read_text(encoding="utf8"))


class TitleStrip(unittest.TestCase):
    def test_every_variant_renders(self):
        variants = [("blocks", names, "none", ()) for names in ("inside", "none")]
        variants += [("plate", names, gesture, at) for names in ("inside", "current")
                     for gesture, at in (("none", ()), ("score", (9,)), ("lamp", (9,)))]
        for place in ("top", "bottom"):
            for style, names, gesture, at in variants:
                for rider in ("crab", "none"):
                    doc = ts.scene(place=place, style=style, names=names, rider=rider, gesture=gesture, at=at)
                    score = Score(project(), doc)
                    for t in (0.0, 11.5, 11.61, 23.9):
                        frame, _, warnings = score.frame(t, 640, 360)
                        key = (place, style, names, rider, gesture, t)
                        self.assertGreater(frame.getbbox()[2], 600, key)
                        self.assertEqual(warnings, [], key)

    def test_narrow_bar_is_thin_and_the_crab_walks_under_it(self):
        def rows(**kw):
            return Score(project(), ts.scene(**kw)).frame(5.0, 1000, 600)[0].getbbox()[3]
        self.assertEqual(rows(rider="none"), 16)
        self.assertEqual(rows(names="none", rider="none"), 7)
        self.assertGreater(rows(names="none"), 7)   # the crab hangs below the bar

    def test_plate_names_stay_legible_over_white_and_black(self):
        c = {k: v["value"] for k, v in ts.scene(style="plate")["controls"].items()}
        # The default plate and every plate film_palette can derive (L 0.22, any hue).
        plates = [c["plate"]] + [film_palette.oklch_to_hex(0.22, 0.018, h) for h in range(0, 360, 30)]
        for plate in plates:
            for footage in ("#000000", "#FFFFFF"):
                ground = over(plate, footage, c["solid"])
                self.assertGreaterEqual(contrast(c["now"], ground), 7, (plate, footage))
                self.assertGreaterEqual(contrast(c["past"], ground), 4.5, (plate, footage))
                self.assertGreaterEqual(contrast(c["next"], ground), 4.5, (plate, footage))

    def test_bar_label_comes_before_the_title(self):
        p = project()
        p["chapters"][2]["bar"] = "Gate"
        score = Score(p, ts.scene())
        values = {"size": 10, "maxWidth": 900}.__getitem__
        self.assertEqual(score._fit(p["chapters"][2], 2, values, lambda n: n, ts.ORDER), "Gate")
        del p["chapters"][2]["bar"]
        self.assertEqual(score._fit(p["chapters"][2], 2, values, lambda n: n, ts.ORDER),
                         " ".join(p["chapters"][2]["title"].split()))

    def test_name_mode_follows_what_fits(self):
        with tempfile.TemporaryDirectory() as tmp:
            job = Path(tmp)
            roomy = {"duration": 60, "chapters": [{"start": 20*k, "title": f"Part {k}"} for k in range(3)]}
            (job/"project.json").write_text(json.dumps(roomy), encoding="utf8")
            self.assertEqual(bar_labels.recommend(bar_labels.audit(job))[0], "inside")
            dense = {"duration": 60, "chapters": [{"start": 1.5*k, "title": f"A long chapter name {k}"}
                                                  for k in range(40)]}
            (job/"project.json").write_text(json.dumps(dense), encoding="utf8")
            self.assertEqual(bar_labels.recommend(bar_labels.audit(job))[0], "none")
            dense["chapters"][0]["bar"] = "Go"     # a bar label that fits is what the strip writes
            (job/"project.json").write_text(json.dumps(dense), encoding="utf8")
            self.assertEqual(bar_labels.audit(job)[0]["shows"], "bar")

    def test_apply_writes_the_project_and_refuses_a_prepared_job(self):
        with tempfile.TemporaryDirectory() as tmp:
            job = Path(tmp)
            (job/"project.json").write_text(json.dumps({"duration": 10, "chapters": [{"start": 0, "title": "A"}]}),
                                            encoding="utf8")
            (job/"manifest.json").write_text("{}", encoding="utf8")
            (job/"labels.tsv").write_text("chapter\tbar\n1\tStart\n", encoding="utf8")
            tool = [sys.executable, str(ROOT/"scripts"/"bar_labels.py")]
            done = subprocess.run(tool + [str(job), "--apply", str(job/"labels.tsv")], capture_output=True, text=True)
            self.assertNotEqual(done.returncode, 0)
            (job/"manifest.json").unlink()
            done = subprocess.run(tool + [str(job/"project.json"), "--apply", str(job/"labels.tsv")],
                                  capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stderr)
            stored = json.loads((job/"project.json").read_text(encoding="utf8"))
            self.assertEqual(stored["chapters"][0]["bar"], "Start")

    def test_fit_order_is_checked(self):
        text = {"draw": "text", "x": 500, "y": 20, "size": 18}
        for bad in ({"field": "title", "order": ["title"]}, {"field": "fit", "order": []},
                    {"field": "fit", "order": ["title", "title"]}, {"field": "fit", "order": ["han"]},
                    {"field": "fit", "order": ["bar", "title", "short", "emoji", "number", "title"]}):
            with self.assertRaises(ValueError, msg=bad):
                Score(project(), {"version": 2, "edge": "top", "layers": [{**text, **bad}]})
        Score(project(), {"version": 2, "edge": "top", "layers": [{**text, "field": "fit", "order": ["bar", "number"]}]})


if __name__ == "__main__":
    unittest.main()
