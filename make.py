#!/usr/bin/env python3
"""One command: a film and its chapter list in, the film with a chapter progress bar out.

    python make.py FILM.mp4 CHAPTERS -o OUT [--skin tape] [--palette kiln] [--rider loaf]

CHAPTERS is either the timestamp list a creator already writes for YouTube

    0:00 Feeding the starter
    0:04 Mix and rest
    1:02:15 Baking

or a Progress Bard project (.json). OUT receives:

    with-bar.mp4     the film with the bar burned in, original audio kept
    overlay.mov      the bar alone: QuickTime Animation with alpha, for any editor
    receipt.md       what was checked: decoded frames against independent renders, the progress contract
    preview.png      one frame of the film with its bar, halfway through the middle chapter
    scene.json       the bar as an editable scene (open it on the desk: commission/bard.py desk)
    project.json, job/, delivery/   the inputs and the full delivery record

Everything runs locally with Python, Pillow, numpy and FFmpeg. A font is found automatically
(one that can write the chapter titles' script); --font chooses another.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = sys.executable

TIME = r"(?:\d{1,2}:)?\d{1,3}:\d{2}(?:[.,]\d{1,3})?"
LEAD = re.compile(rf"^\s*[\[(]?(?P<t>{TIME})[\])]?\s*(?:[-–—:|·.]\s*)?(?P<title>.+?)\s*$")
TAIL = re.compile(rf"^\s*(?P<title>.+?)\s*(?:[-–—:|·]\s*)?[\[(]?(?P<t>{TIME})[\])]?\s*$")


def seconds(code):
    value = 0.0
    for part in code.replace(",", ".").split(":"):
        value = value * 60 + float(part)
    return value


def parse_timestamps(text):
    """YouTube-style chapter lines, time first or last. Other lines are ignored."""
    rows = []
    for line in text.splitlines():
        line = line.strip().lstrip("\ufeff").lstrip("-*•").strip()
        if not line:
            continue
        m = LEAD.match(line) or TAIL.match(line)
        if m and m.group("title").strip():
            rows.append((seconds(m.group("t")), m.group("title").strip()))
    if not rows:
        raise SystemExit("no chapter lines found: write one per line, like '0:00 Intro' or '1:02:15 Baking'")
    rows.sort()
    if rows[0][0] > 0:
        rows.insert(0, (0.0, "Intro"))
        print("note: the list did not start at 0:00, so a chapter 'Intro' was added at 0:00")
    out, seen = [], set()
    for t, title in rows:
        if t in seen:
            raise SystemExit(f"two chapters start at {t:g}s")
        seen.add(t)
        out.append((t, title))
    return out


def language(titles):
    text = "".join(titles)
    if re.search(r"[\u3040-\u30ff]", text):
        return "ja"
    if re.search(r"[\u4e00-\u9fff\u3400-\u4dbf]", text):
        return "zh"
    if re.search(r"[\uac00-\ud7af]", text):
        return "ko"
    return "en"


FONTS = {
    "latin": ["C:/Windows/Fonts/segoeui.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf",
              "/System/Library/Fonts/Helvetica.ttc", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
              "/usr/share/fonts/dejavu/DejaVuSans.ttf", "/usr/share/fonts/TTF/DejaVuSans.ttf"],
    "zh": ["C:/Windows/Fonts/msjh.ttc", "C:/Windows/Fonts/msyh.ttc", "/System/Library/Fonts/PingFang.ttc",
           "/System/Library/Fonts/STHeiti Medium.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
           "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc", "/usr/share/fonts/google-noto-cjk/NotoSansCJK-Regular.ttc"],
    "ja": ["C:/Windows/Fonts/YuGothM.ttc", "C:/Windows/Fonts/meiryo.ttc", "C:/Windows/Fonts/msgothic.ttc",
           "/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc", "/System/Library/Fonts/Hiragino Sans GB.ttc",
           "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc"],
    "ko": ["C:/Windows/Fonts/malgun.ttf", "/System/Library/Fonts/AppleSDGothicNeo.ttc",
           "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc"],
}


def find_font(lang):
    for path in FONTS.get(lang, []) + FONTS["latin"]:
        if Path(path).is_file():
            return Path(path)
    raise SystemExit("no usable font found on this computer; pass one with --font PATH (a .ttf, .otf or .ttc)")


def probe_duration(film):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(film)],
                         capture_output=True, text=True)
    if out.returncode:
        raise SystemExit(f"ffprobe could not read {film}: {out.stderr.strip()[-400:]}")
    return float(json.loads(out.stdout)["format"]["duration"])


def video_duration(film):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "V:0", "-show_entries",
                          "stream=duration:format=duration", "-of", "json", str(film)], capture_output=True, text=True)
    data = json.loads(out.stdout or "{}")
    for s in data.get("streams", []):
        if s.get("duration"):
            return float(s["duration"])
    return float(data.get("format", {}).get("duration", 0)) or probe_duration(film)


def has_audio(film):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                          "-of", "csv=p=0", str(film)], capture_output=True, text=True)
    return bool(out.stdout.strip())


def project_from(chapters, film):
    duration = video_duration(film)
    if chapters.suffix.lower() == ".json":
        project = json.loads(chapters.read_text(encoding="utf-8"))
        if abs(project.get("duration", duration) - duration) > 0.05:
            print(f"note: the project says {project.get('duration')}s, the film lasts {duration:.3f}s; using the film's length")
        project["duration"] = round(duration, 6)
        return project
    rows = parse_timestamps(chapters.read_text(encoding="utf-8-sig"))
    late = [title for t, title in rows if t >= duration]
    if late:
        raise SystemExit(f"{len(late)} chapter(s) start after the film ends ({duration:.1f}s): {late[0]!r}")
    titles = [unicodedata.normalize("NFC", title) for _, title in rows]
    return {
        "version": 2, "language": language(titles), "compact": "auto", "reducedMotion": False,
        "duration": round(duration, 6),
        "chapters": [{"id": f"ch-{i + 1:02d}", "start": round(t, 6), "title": title}
                     for i, ((t, _), title) in enumerate(zip(rows, titles))],
    }


def step(label, args, log):
    print(f"  {label} …", flush=True)
    started = time.time()
    p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT)
    log.write(f"$ {' '.join(map(str, args))}\n{p.stdout}{p.stderr}\n")
    if p.returncode:
        tail = (p.stderr or p.stdout).strip().splitlines()[-6:]
        raise SystemExit(f"{label} failed:\n  " + "\n  ".join(tail) + "\n(full log: make.log)")
    print(f"    done in {time.time() - started:.1f}s", flush=True)
    return p.stdout


def preview_time(project):
    """Halfway through the chapter that holds the film's midpoint: the bar is well under way and the
    current title sits in the middle of its own chapter."""
    duration = float(project["duration"])
    starts = [float(c["start"]) for c in project["chapters"]] + [duration]
    mid = duration / 2
    for a, b in zip(starts, starts[1:]):
        if a <= mid < b:
            return (a + b) / 2
    return mid


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace") if stream.isatty() else stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__.split("\n\n", 1)[1])
    ap.add_argument("film", type=Path, help="the finished film")
    ap.add_argument("chapters", type=Path, help="YouTube-style timestamps (.txt) or a project (.json)")
    ap.add_argument("-o", "--out", type=Path, required=True, help="a new folder for the results")
    ap.add_argument("--skin", default="classic", help="classic, tape, sprocket, ink, pixel or tabs")
    ap.add_argument("--palette", default="original",
                    help="original, pastel, risograph, neon, vellum, kiln, transit, film (from the frames), or #RRGGBB,…")
    ap.add_argument("--rider", default="crab", help="crab, loaf, tram, lantern, boat, sprout, bot, runner, none, or a rider file")
    ap.add_argument("--names", choices=["auto", "inside", "none"], default="auto",
                    help="write chapter names in the bar; auto decides from how much room each segment has")
    ap.add_argument("--place", choices=["top", "bottom"], default="top", help="edge of the picture (default top, clear of subtitles)")
    ap.add_argument("--font", type=Path, help="font file for the names (found automatically when omitted)")
    ap.add_argument("--face", type=int, default=0, help="face index inside a .ttc collection")
    ap.add_argument("--no-film", action="store_true", help="make the overlay only, skip with-bar.mp4")
    a = ap.parse_args(argv)

    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise SystemExit("FFmpeg (ffmpeg and ffprobe) must be on PATH: https://ffmpeg.org/download.html")
    film, chapters = a.film.resolve(), a.chapters.resolve()
    for p in (film, chapters):
        if not p.is_file():
            raise SystemExit(f"not found: {p}")
    out = a.out.resolve()
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} is not empty; choose a new folder")
    out.mkdir(parents=True, exist_ok=True)

    project = project_from(chapters, film)
    (out / "project.json").write_text(json.dumps(project, ensure_ascii=False, indent=1), encoding="utf-8")
    font = a.font.resolve() if a.font else find_font(project.get("language", "en"))
    n = len(project["chapters"])
    print(f"Progress Bard · {film.name}: {n} chapters over {project['duration']:.1f}s · font {font.name}")

    with open(out / "make.log", "w", encoding="utf-8") as log:
        step("sampling the film", [PY, "commission/bard.py", "prepare", film, out / "project.json", "-o", out / "job"], log)
        names = [] if a.names == "auto" else ["--names", a.names]
        step("drawing the bar", [PY, "scripts/title_strip.py", "--film", out / "job", "--skin", a.skin,
                                 "--palette", a.palette, "--rider", a.rider, "--place", a.place,
                                 "--font", font, *names, "-o", out / "scene.json"], log)
        video = [] if a.no_film else ["--video", film]
        step("rendering and checking every cut", [PY, "commission/bard.py", "deliver", out / "job", out / "scene.json",
                                                  "-o", out / "delivery", "--font", font, "--face", str(a.face), *video], log)
        shutil.copyfile(out / "delivery" / "master.mov", out / "overlay.mov")
        shutil.copyfile(out / "delivery" / "receipt.md", out / "receipt.md")
        if not a.no_film:
            proof = out / "delivery" / "proof.mp4"
            if has_audio(film):
                step("adding the original sound", ["ffmpeg", "-v", "error", "-y", "-i", proof, "-i", film,
                                                   "-map", "0:v:0", "-map", "1:a?", "-c:v", "copy", "-c:a", "copy",
                                                   "-shortest", "-movflags", "+faststart", out / "with-bar.mp4"], log)
            else:
                shutil.copyfile(proof, out / "with-bar.mp4")
            at = preview_time(project)
            step("saving a preview frame", ["ffmpeg", "-v", "error", "-y", "-ss", f"{at:.3f}", "-i", out / "with-bar.mp4",
                                            "-frames:v", "1", out / "preview.png"], log)

    receipt = json.loads((out / "delivery" / "receipt.json").read_text(encoding="utf-8"))
    checks = receipt["frame_checks"]
    same = sum(r["decoded_matches_render"] for r in checks)
    contract = receipt["progress_contract"]
    print()
    print(f"{'PASS' if receipt['passed'] else 'FAIL'} · {same}/{len(checks)} decoded frames identical to independent renders"
          f" · progress contract {'pass' if contract['passed'] else 'FAIL'}")
    if not a.no_film:
        print(f"  {out / 'with-bar.mp4'}   the film with its bar")
        print(f"  {out / 'preview.png'}   one frame of it, to check the look or share")
    print(f"  {out / 'overlay.mov'}   the bar alone, with alpha, for an editor")
    print(f"  {out / 'receipt.md'}   what was checked")
    print(f"Change the look: python commission/bard.py desk {out / 'job'} {out / 'scene.json'} -o {out / 'desk.html'}"
          f" --video {film} --font {font}")
    return 0 if receipt["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
