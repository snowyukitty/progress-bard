"""make.py: the one-command path from a film and its chapter list to the film with a bar."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import make  # noqa: E402


class Timestamps(unittest.TestCase):
    def test_youtube_style_lines(self):
        rows = make.parse_timestamps("""Chapters:
0:00 Intro
1:05 - The kitchen
[12:30] Baking
1:02:15 Morning

thanks for watching!""")
        self.assertEqual(rows, [(0.0, "Intro", ""), (65.0, "The kitchen", ""), (750.0, "Baking", ""), (3735.0, "Morning", "")])

    def test_time_last_and_cjk(self):
        rows = make.parse_timestamps("開場 0:00\n市場の朝 — 0:42\n夜市 (3:10)")
        self.assertEqual(rows, [(0.0, "開場", ""), (42.0, "市場の朝", ""), (190.0, "夜市", "")])
        self.assertEqual(make.language([t for _, t, _ in rows]), "ja")
        self.assertEqual(make.language(["開場", "夜市"]), "zh")
        self.assertEqual(make.language(["Intro"]), "en")

    def test_missing_zero_gets_an_intro(self):
        rows = make.parse_timestamps("0:10 First\n0:20 Second")
        self.assertEqual(rows[0], (0.0, "Intro", ""))

    def test_bar_labels_and_short_words(self):
        rows = make.parse_timestamps("0:00 Intro\n0:29 Scoring the crust | Scoring\n0:40 The crust sings")
        self.assertEqual(rows[1], (29.0, "Scoring the crust", "Scoring"))
        self.assertEqual([make.short_word(t) for t in ("The crust sings", "Into the oven", "Morning", "夜の市場")],
                         ["Crust", "Oven", "", ""])

    def test_preview_moment_clears_the_title(self):
        project = {"duration": 40.0, "chapters": [{"start": 0.0, "title": "Intro"},
                                                   {"start": 10.0, "title": "Into the oven"},
                                                   {"start": 30.0, "title": "End"}]}
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "project.json"
            f.write_text(json.dumps(project), encoding="utf-8")
            at = make.clear_of_title(f, "paper", 1280, make.find_font("en"), 20.0)
        self.assertTrue(10.0 + 0.7 * 20.0 <= at <= 10.0 + 0.92 * 20.0, at)

    def test_refusals(self):
        with self.assertRaises(SystemExit):
            make.parse_timestamps("no times here")
        with self.assertRaises(SystemExit):
            make.parse_timestamps("0:00 A\n0:00 B")


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg")
class EndToEnd(unittest.TestCase):
    def test_film_with_sound(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            film = tmp / "clip.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=24:duration=6",
                            "-f", "lavfi", "-i", "sine=frequency=440:duration=6", "-c:v", "libx264", "-pix_fmt",
                            "yuv420p", "-c:a", "aac", "-shortest", str(film)], check=True)
            (tmp / "chapters.txt").write_text("0:00 Opening\n0:02 Middle\n0:04 Ending\n", encoding="utf-8")
            code = make.main([str(film), str(tmp / "chapters.txt"), "-o", str(tmp / "out"), "--skin", "paper",
                              "--palette", "kiln", "--rider", "loaf"])
            self.assertEqual(code, 0)
            out = tmp / "out"
            for name in ("with-bar.mp4", "overlay.mov", "receipt.md", "preview.png", "preview-closeup.png", "scene.json",
                         "project.json"):
                self.assertTrue((out / name).is_file(), name)
            receipt = json.loads((out / "delivery" / "receipt.json").read_text(encoding="utf-8"))
            self.assertTrue(receipt["passed"])
            self.assertTrue(receipt["progress_contract"]["passed"])
            streams = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type",
                                                 "-of", "json", str(out / "with-bar.mp4")],
                                                capture_output=True, text=True).stdout)["streams"]
            self.assertEqual(sorted(s["codec_type"] for s in streams), ["audio", "video"])
            project = json.loads((out / "project.json").read_text(encoding="utf-8"))
            self.assertEqual([c["title"] for c in project["chapters"]], ["Opening", "Middle", "Ending"])
            with self.assertRaises(SystemExit):   # never writes into a folder that holds results
                make.main([str(film), str(tmp / "chapters.txt"), "-o", str(out)])
            self.assertEqual(make.free_folder(out), tmp / "out-2")

    def test_looks_sheet(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            film = tmp / "clip.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=24:duration=4",
                            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(film)], check=True)
            (tmp / "chapters.txt").write_text("0:00 Opening\n0:02 Ending | End\n", encoding="utf-8")
            self.assertEqual(make.main([str(film), str(tmp / "chapters.txt"), "-o", str(tmp / "looks"), "--looks"]), 0)
            from PIL import Image
            with Image.open(tmp / "looks" / "looks.png") as im:
                self.assertGreaterEqual(im.width, 1280)
            self.assertFalse((tmp / "looks" / "with-bar.mp4").exists())
            self.assertTrue((tmp / "looks" / "looks-closeup.png").is_file())
            project = json.loads((tmp / "looks" / "project.json").read_text(encoding="utf-8"))
            self.assertEqual(project["chapters"][1]["bar"], "End")


if __name__ == "__main__":
    unittest.main()
