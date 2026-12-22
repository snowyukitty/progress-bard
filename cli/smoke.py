#!/usr/bin/env python3
"""Progress Bard | Exercise both CLI entry points in a temporary folder."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

render = [sys.executable, str(Path(__file__).resolve().with_name("render.py")), *sys.argv[1:]]
variants = [sys.executable, str(Path(__file__).resolve().with_name("variants.py")), *sys.argv[1:]]
ff = ["ffmpeg", "-v", "error", "-nostdin"]


def run(*cmd):
    return subprocess.check_output(cmd)


def reject(*cmd):
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.returncode and b"Traceback" not in proc.stderr, proc.stderr


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def streams(path):
    return json.loads(run("ffprobe", "-v", "error", "-show_streams", "-of", "json", path))["streams"]


def pixels(path):
    return run(*ff, "-i", path, "-vframes", "1", "-f", "rawvideo", "-pix_fmt", "rgba", "-")


def check_alpha(path):
    alpha = pixels(path)[3::4]
    assert len(alpha) == 640 * 360 and min(alpha) == 0 and max(alpha) > 200
    assert not any(alpha[:640 * 180])
    assert any(0 < a < 255 for a in alpha)


def check_dense_batch(d):
    source = d / "密集 章節.json"
    chapters = [
        dict(start=0, title="A tiny opening chapter", short="In", han="序", kanji="始", emoji="🎬",
             color="#ff7700", evidence="Keep source text"),
        dict(start=.035, title="沿海岸線看日落", short="日落", han="暮", kanji="夕", emoji="🌅"),
        dict(start=.104, title="東京駅を出発", short="駅", han="站", kanji="駅", emoji="🚉"),
        dict(start=.2, title="Family 👩‍👩‍👧‍👦 and friends", emoji="👩‍👩‍👧‍👦")
    ]
    original = dict(duration=1, chapters=chapters, font="mono", palette="tea")
    source.write_text(json.dumps(original, ensure_ascii=False), encoding="utf-8-sig")
    saved = source.read_bytes()
    defaults = d / "defaults.json"
    run(*render, source, "-o", defaults)
    p = read(defaults)
    assert (p["type"], p["language"], p["compact"]) == ("blocks", "mixed", "auto")
    assert p["chapters"] == chapters
    reject(*render, source, "-o", source, "--force")
    reject(*render, source, "-o", defaults, "--force", "--size", "300x300")
    assert source.read_bytes() == saved and read(defaults) == p
    reject(*render, source, "--compact", "unknown", "-o", d / "bad.png")
    reject(*render, source, "--language", "unknown", "-o", d / "bad.png")
    reject(*render, source, "--fps", "1/0", "-o", d / "bad.mov")
    reject(*render, source, "--dense", "-o", d / "bad.json")

    out = d / "styles"
    out.mkdir()
    run(*variants, source, "--format", "json", "--out", out, "--language", "ja",
        "--compact", "kanji", "--match", "--manifest")
    manifest = read(out / "manifest.json")
    styles = [x["style"] for x in manifest["files"]]
    assert len(styles) == len(set(styles)) == 13 and {"folio", "signal", "tide"} <= set(styles)
    for name in styles:
        p = read(out / f"{name}.json")
        assert p["type"] == name and p["compact"] == "kanji" and p["language"] == "ja"
        assert p["chapters"] == chapters and p["font"] == "mono" and p["palette"] == "tea"
    reject(*variants, source, "--out", out, "--format", "json")
    assert read(out / "manifest.json") == manifest

    proofs = d / "proofs"
    modes = ("han", "kanji", "emoji", "plain", "auto")
    run(*variants, source, "--out", proofs, "--only", "folio", "signal", "tide", "folio",
        "--compare-compact", *modes, "--language", "zh-Hant", "--size", "320x180",
        "--at-chapters", "--manifest")
    manifest = read(proofs / "manifest.json")
    files = manifest["files"]
    assert len(files) == 3 * len(modes) * len(chapters)
    assert len(manifest["labelPlans"]) == 3 * len(modes)
    for row in files:
        assert row["at"] == chapters[row["chapter"] - 1]["start"]
        plan = manifest["labelPlans"][row["labelPlan"]]
        assert len(plan) == len(chapters)
        for label in plan:
            assert label["width"] <= label["budget"] + .0001
            assert label["kind"] != "kanji"
            if row["compact"] == "plain":
                assert label["kind"] in ("title", "short", "index", "tick")
        path = proofs / row["path"]
        assert row["language"] == "zh-Hant" and row["compact"] in modes
        assert path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    for name in ("folio", "signal", "tide"):
        alpha = pixels(proofs / "han" / name / "001.png")[3::4]
        assert len(alpha) == 320 * 180 and min(alpha) == 0 and max(alpha) > 0

    dense = d / "dense.json"
    run(*render, "--dense", "--compact", "emoji", "--reduced-motion", "-o", dense)
    demo = read(dense)
    assert len(demo["chapters"]) == 16 and demo["compact"] == "emoji" and demo["reducedMotion"]

    bad = d / "bad.json"
    bad.write_text('{"duration": 2, "chapters": [{"start":0,"title":"a"},{"start":0,"title":"b"}]}')
    reject(*variants, bad, "--out", d / "failed")
    assert not (d / "failed").exists()
    assert source.read_bytes() == saved


def main(d):
    check_dense_batch(d)
    captions, project = d / "字幕.srt", d / "專案.json"
    captions.write_text("1\n00:00:00,000 --> 00:00:00,200\n開頭\n\n"
                        "2\n00:00:00,510 --> 00:00:00,800\n最後，收尾\n", encoding="utf-8")
    run(*render, captions, "--duration", "1", "--count", "2", "--style", "cat", "--language", "en",
        "--position", "bottom", "-o", project)
    p = read(project)
    assert p["language"] == "en"
    assert [c["start"] for c in p["chapters"]] == [0, .51] and p["type"] == "cat"
    still = d / "frame.png"
    run(*render, project, "--size", "640x360", "--at", "0.25", "-o", still)
    check_alpha(still)
    saved = still.read_bytes()
    rejected = subprocess.run([*render, "-o", still], stderr=subprocess.PIPE)
    assert rejected.returncode != 0 and still.read_bytes() == saved
    for codec in ("prores", "qtrle"):
        mov = d / (codec + ".mov")
        run(*render, project, "--size", "640x360", "--strip", "110", "--at", ".25",
            "--length", ".4", "--codec", codec, "--fps", "30000/1001", "-o", mov)
        s = streams(mov)[0]
        assert s["codec_name"] == codec and s["avg_frame_rate"] == "30000/1001" and int(s["nb_frames"]) == 12
        check_alpha(mov)
        if codec == "qtrle":
            a, b = pixels(still), pixels(mov)
            assert a[3::4] == b[3::4], "cropped and full-frame alpha differ"
    source, result = d / "source.mp4", d / "composite.mp4"
    run(*ff, "-f", "lavfi", "-i", "color=black:size=640x360:duration=1:rate=24",
        "-f", "lavfi", "-i", "anullsrc=d=1", "-c:v", "libx264", "-c:a", "aac", source)
    run(*render, project, "-i", source, "--position", "top", "--strip", "110", "-o", result)
    v, a = streams(result)
    assert (v["codec_name"], v["nb_frames"], a["codec_name"]) == ("h264", "24", "aac")
    red = pixels(result)[::4]
    assert max(red[:640 * 100]) > 120 and max(red[640 * 180:]) < 15
    print("PASS  Progress Bard | 13 styles | 5 label policies | 4 languages | SRT | PNG | MOV | MP4 | no overwrite")


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        main(Path(folder))
