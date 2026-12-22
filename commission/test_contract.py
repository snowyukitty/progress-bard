"""The progress contract must pass a real chapter progress bar and catch each way of not being one."""
import json
import unittest
from pathlib import Path

from contract import check
from score import Score

HERE = Path(__file__).resolve().parent
# Uneven chapters on purpose: equal-width cells can then never pass for a time-proportional track.
PROJECT = {"duration": 30, "chapters": [
    {"start": 0, "title": "Open", "short": "Open"},
    {"start": 2, "title": "Long middle", "short": "Middle"},
    {"start": 17, "title": "Short", "short": "Short"},
    {"start": 19, "title": "Close", "short": "Close"}]}
SIZE, FPS = (480, 270), "24"

LABEL = {"draw": "text", "field": "short", "x": 20, "y": 30, "size": 24, "align": "left"}
TRACK = {"draw": "box", "x": 0, "y": 80, "w": 1000, "h": 10, "color": "#333333"}
FILL = {"draw": "box", "x": 0, "y": 80, "w": "1000*p", "h": 10}
TICKS = {"draw": "box", "each": "chapter", "x": "1000*left-1.5", "w": 3, "y": 76, "h": 18,
         "color": "#000000", "when": "i>0"}


def scene(*layers):
    return {"version": 2, "band": 100, "layers": list(layers)}


def run(*layers):
    return check(Score(PROJECT, scene(*layers)), *SIZE, FPS)


class Contract(unittest.TestCase):
    def test_a_real_bar_passes(self):
        report = run(TRACK, FILL, TICKS, LABEL)
        self.assertTrue(report["passed"], json.dumps(report, indent=1))

    def test_the_baseline_passes(self):
        report = check(Score(PROJECT, json.loads((HERE/"baseline"/"edge-rail.json").read_text(encoding="utf8"))),
                       *SIZE, FPS)
        self.assertTrue(report["passed"], json.dumps(report, indent=1))

    def test_title_card_and_counter_fail(self):
        number = dict(LABEL, field="number", x=900, align="right")
        report = run(LABEL, number)
        self.assertFalse(report["P2_position"]["passed"])
        self.assertTrue(report["P4_cut"]["passed"])  # it does name the chapter, it just is not a bar
        self.assertFalse(report["passed"])

    def test_equal_width_steps_fail(self):
        cells = {"draw": "box", "each": "chapter", "x": "4+250*i", "w": 242, "y": 80, "h": 10,
                 "color": "#ffffff", "opacity": "mix(0.25,1,i<=k)"}
        report = run(cells, LABEL)
        self.assertFalse(report["P2_position"]["passed"])

    def test_bar_without_boundaries_fails(self):
        report = run(TRACK, FILL, LABEL)
        self.assertTrue(report["P2_position"]["passed"])
        self.assertFalse(report["P3_chapters"]["passed"])

    def test_late_label_fails(self):
        report = run(TRACK, FILL, TICKS, dict(LABEL, when="elapsed>0.5"))
        self.assertFalse(report["P4_cut"]["passed"])

    def test_moving_rider_and_fading_name_pass(self):
        rider = {"draw": "box", "each": "chapter", "x": "1000*p-4", "w": 8, "y": 50, "h": 8,
                 "color": ["#ff4040", "#40ff40", "#4040ff", "#ffff40"], "when": "active"}
        name = dict(LABEL, opacity="1-clip((elapsed-1.0)/0.4)")
        report = run(TRACK, FILL, TICKS, rider, name)
        self.assertTrue(report["P4_cut"]["passed"], json.dumps(report["P4_cut"], indent=1))

    def test_a_rider_hopping_at_the_cut_is_not_a_late_mark(self):
        # The narrow Title Strip on a 40-chapter film: no text, so the crab (which hops at each cut and
        # walks with the playhead) is most of what changes. Two frames after a cut it is in the air or
        # a pixel aside; it was on screen all along, so it is not a late mark.
        import sys
        sys.path.insert(0, str(HERE.parent/"scripts"))
        from title_strip import scene as title_strip
        night = json.loads((HERE.parent/"trials"/"night-market"/"job"/"project.json").read_text(encoding="utf8"))
        report = check(Score(night, title_strip(names="none")), 1280, 720, "24")
        self.assertEqual(report["P4_cut"]["identified"], report["P4_cut"]["cuts"],
                         json.dumps(report["P4_cut"], indent=1))
        # A name that appears half a second after the cut is still late, beside a hopping rider or not.
        hop = "8*sin(pi*clip(elapsed/0.45))"
        rider = {"draw": "box", "each": "chapter", "x": "1000*p-15", "w": 30, "y": f"50-{hop}", "h": 14,
                 "color": ["#ff4040", "#40ff40", "#4040ff", "#ffff40"], "when": "active"}
        self.assertFalse(run(TRACK, FILL, TICKS, dict(LABEL, when="elapsed>0.5"), rider)["P4_cut"]["passed"])

    def test_the_phase_ribbon_passes(self):
        report = check(Score(PROJECT, json.loads((HERE/"baseline"/"phase-ribbon.json").read_text(encoding="utf8"))),
                       *SIZE, FPS)
        self.assertTrue(report["passed"], json.dumps(report, indent=1))

    def test_names_inside_the_bar_pass(self):
        report = check(Score(PROJECT, json.loads((HERE/"baseline"/"title-strip.json").read_text(encoding="utf8"))),
                       *SIZE, FPS)
        self.assertTrue(report["passed"], json.dumps(report, indent=1))

    def test_unnamed_bar_fails_the_cut(self):
        report = run(TRACK, FILL, TICKS)
        self.assertTrue(report["P2_position"]["passed"])
        self.assertFalse(report["P4_cut"]["passed"])

    def test_hairline_fails_on_a_phone(self):
        report = run(dict(TRACK, h=1.6), dict(FILL, h=1.6), dict(TICKS, y=79, h=3), LABEL)
        self.assertTrue(report["P2_position"]["passed"])
        self.assertFalse(report["P5_phone"]["passed"])


if __name__ == "__main__":
    unittest.main()
