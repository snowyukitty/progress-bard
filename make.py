#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["Pillow>=10.1", "numpy", "regex"]
# ///
"""One command: a film and its chapter list in, the film with a chapter progress bar out.

    python make.py FILM.mp4 CHAPTERS -o OUT [--skin tide] [--palette kiln] [--rider loaf]

CHAPTERS is either the timestamp list a creator already writes for YouTube

    0:00 Feeding the starter
    0:04 Mix and rest
    1:02:15 Baking

or a Progress Bard project (.json). OUT receives:

    with-bar.mp4     the film with the bar burned in, original audio kept
    overlay.mov      the bar alone: QuickTime Animation with alpha, for an editor (--overlay-all-key for
                     editors that refuse delta frames, such as Premiere: every frame a key frame, larger)
    receipt.md       what was checked: decoded frames against independent renders, the progress contract
    preview.png      one frame of the film with its bar, halfway through the middle chapter
    scene.json       the bar as an editable scene (open it on the desk: commission/bard.py desk)
    project.json, job/, delivery/   the inputs and the full delivery record

Everything runs locally with Python, Pillow, numpy and FFmpeg. A font is found automatically
(one that can write the chapter titles' script); --font chooses another.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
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
            title, _, label = m.group("title").partition(" | ")
            rows.append((seconds(m.group("t")), title.strip(), label.strip()))
    if not rows:
        raise SystemExit("no chapter lines found: write one per line, like '0:00 Intro' or '1:02:15 Baking'")
    rows.sort()
    if rows[0][0] > 0:
        rows.insert(0, (0.0, "Intro", ""))
        print("note: the list did not start at 0:00, so a chapter 'Intro' was added at 0:00")
    out, seen = [], set()
    for t, title, label in rows:
        if t in seen:
            raise SystemExit(f"two chapters start at {t:g}s")
        seen.add(t)
        out.append((t, title, label))
    return out


SMALL_WORDS = {"a", "an", "the", "of", "and", "or", "to", "in", "on", "at", "for", "with", "into", "from", "by", "my", "our", "your"}


def short_word(title):
    """A one-word name for a segment too narrow for the title: the first word that is not a small one,
    for titles written with spaces. Scripts written without spaces get none."""
    words = [w.strip(".,:;!?\"'()[]") for w in title.split()]
    if len(words) < 2:
        return ""
    for w in words:
        if w and w.lower() not in SMALL_WORDS:
            return w[:1].upper() + w[1:]
    return ""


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
    late = [title for t, title, _ in rows if t >= duration]
    if late:
        raise SystemExit(f"{len(late)} chapter(s) start after the film ends ({duration:.1f}s): {late[0]!r}")
    chapters = []
    for i, (t, title, label) in enumerate(rows):
        title = unicodedata.normalize("NFC", title)
        c = {"id": f"ch-{i + 1:02d}", "start": round(t, 6), "title": title}
        if label:
            c["bar"] = unicodedata.normalize("NFC", label)
        elif short_word(title):
            c["short"] = short_word(title)
        chapters.append(c)
    return {
        "version": 2, "language": language([c["title"] for c in chapters]), "compact": "auto",
        "reducedMotion": False, "duration": round(duration, 6), "chapters": chapters,
    }


def film_size(film):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "V:0", "-show_entries", "stream=width,height",
                          "-of", "json", str(film)], capture_output=True, text=True)
    s = (json.loads(out.stdout or "{}").get("streams") or [{}])[0]
    return int(s.get("width", 1920)), int(s.get("height", 1080))


def report_names(project_file, skin, width, font):
    """Before the long render: say which chapters will not show their title, and how to choose."""
    sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "commission")]
    import bar_labels
    from strip_parts import skins
    rows = bar_labels.audit(project_file, "blocks", skins.DEFAULT_TALL.get(skin, 16), width, font)
    chapters = json.loads(Path(project_file).read_text(encoding="utf-8"))["chapters"]
    misses = [(r, c) for r, c in zip(rows, chapters) if r["shows"] not in ("title", "bar")]
    full = sum(r["shows"] == "title" for r in rows)
    yours = sum(r["shows"] == "bar" for r in rows)
    shorter = sum(r["shows"] == "short" for r in rows)
    blank = len(misses) - shorter
    parts = [f"{full} of {len(rows)} chapters show their full title"]
    parts += [f"{yours} the short name you gave"] if yours else []
    parts += [f"{shorter} a shorter word"] if shorter else []
    parts += [f"{blank} no name (too narrow)"] if blank else []
    print("  names: " + ", ".join(parts))
    for r, c in misses:
        stamp = f"{int(c['start'] // 60)}:{int(c['start'] % 60):02d}"
        shown = f"shows {r['text']!r}" if r["shows"] == "short" else ("shows its number" if r["shows"] == "number"
                                                                      else "has room for colour only")
        print(f"    {c['title']!r} {shown}; about {r['chars']} characters fit. To choose the words, write"
              f" '{stamp} {c['title']} | Your words'")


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


def middle_time(project):
    """Halfway through the chapter that holds the film's midpoint."""
    duration = float(project["duration"])
    starts = [float(c["start"]) for c in project["chapters"]] + [duration]
    mid = duration / 2
    for a, b in zip(starts, starts[1:]):
        if a <= mid < b:
            return (a + b) / 2
    return mid


def frame_at(film, t):
    """One frame of the film as a PIL image (RGB)."""
    import io
    from PIL import Image
    png = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(film), "-frames:v", "1",
                          "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True).stdout
    return Image.open(io.BytesIO(png)).convert("RGB")


def edge_brightness(film, duration, place):
    """Mean brightness (0-255) of the strip of picture the bar will cover, over five frames."""
    from PIL import ImageStat
    values = []
    for share in (0.1, 0.3, 0.5, 0.7, 0.9):
        try:
            img = frame_at(film, duration * share).convert("L")
        except Exception:
            continue
        w, h = img.size
        band = round(h * 0.12)
        values.append(ImageStat.Stat(img.crop((0, 0, w, band) if place == "top" else (0, h - band, w, h))).mean[0])
    return sum(values) / len(values) if values else 255.0


def preview_time(project, film=None, moments=None):
    """The moment to show: in a chapter in the body of the film (a fifth to 85% through, so the bar is
    well under way), the one whose picture is the most colourful and detailed. With `moments`, only
    those clear of each chapter's name are considered. Without the film, the middle of the chapter that
    holds the film's midpoint."""
    if film is None:
        return middle_time(project)
    import numpy as np
    from PIL import ImageFilter
    duration = float(project["duration"])
    starts = [float(c["start"]) for c in project["chapters"]] + [duration]
    candidates = [(a + b) / 2 for a, b in zip(starts, starts[1:]) if 0.2 * duration <= (a + b) / 2 <= 0.85 * duration]
    if moments:   # the moments clear of the chapter names, in the same chapters
        keep = [k for k, (a, b) in enumerate(zip(starts, starts[1:])) if 0.2 * duration <= (a + b) / 2 <= 0.85 * duration]
        candidates = [t for k in keep for t in moments[k]] or candidates
    best, best_score = middle_time(project), -1.0
    for t in candidates:
        try:
            im = frame_at(film, t).resize((320, 180))
        except Exception:
            continue
        x = np.asarray(im, float)
        rg, yb = x[..., 0] - x[..., 1], 0.5 * (x[..., 0] + x[..., 1]) - x[..., 2]
        colour = np.hypot(rg.std(), yb.std()) + 0.3 * np.hypot(rg.mean(), yb.mean())
        edges = np.asarray(im.convert("L").filter(ImageFilter.FIND_EDGES), float).mean()
        if colour + 4 * edges > best_score:
            best, best_score = t, colour + 4 * edges
    return best


def clear_moments(project_file, skin, width, font):
    """For each chapter, the two moments at which the playhead stands just clear of its centred name,
    one on each side, so a preview shows the played and unplayed parts beside the name, not a line
    through it."""
    sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "commission")]
    import bar_labels
    from strip_parts import skins
    project = json.loads(Path(project_file).read_text(encoding="utf-8"))
    duration = float(project["duration"])
    starts = [float(c["start"]) for c in project["chapters"]] + [duration]
    rows = bar_labels.audit(project_file, "blocks", skins.DEFAULT_TALL.get(skin, 16), width, font)
    moments = []
    for (a, b), row in zip(zip(starts, starts[1:]), rows):
        segment = (b - a) / duration * width
        text = len(row["text"]) * row["room"] / row["chars"] if row["chars"] and row["text"] else 0
        off = min(0.42, max(0.2, text / segment / 2 + 0.1)) if segment else 0.2   # a tenth of the chapter clear of the name
        moments.append((a + (0.5 - off) * (b - a), a + (0.5 + off) * (b - a)))
    return moments


def clear_of_title(project_file, skin, width, font, at):
    """The later clear moment of the chapter that holds `at`."""
    project = json.loads(Path(project_file).read_text(encoding="utf-8"))
    starts = [float(c["start"]) for c in project["chapters"]]
    k = max(i for i, s in enumerate(starts) if s <= at)
    return clear_moments(project_file, skin, width, font)[k][1]


def bar_window(project, at, width):
    """The stretch of the bar around the playhead: from the start of the chapter before the current one
    to the end of the one after, so it starts and ends on a cut; between 20% and 60% of the width."""
    duration = float(project["duration"])
    starts = [float(c["start"]) for c in project["chapters"]] + [duration]
    k = max(i for i, s in enumerate(starts[:-1]) if s <= at)
    a, b = starts[max(0, k - 1)] / duration * width, starts[min(len(starts) - 1, k + 2)] / duration * width
    lo, hi = 0.2 * width, 0.6 * width
    if b - a < lo or b - a > hi:
        span = min(max(b - a, lo), hi)
        centre = at / duration * width if b - a > hi else (a + b) / 2
        a = min(max(0, centre - span / 2), width - span)
        b = a + span
    return round(a), round(b)


def draw_closeup(clean, project, scene, at, font, face, place, band=None):
    """The bar around the playhead, drawn again by the same renderer at a larger size over the frame
    enlarged by whole pixels: the design itself at a readable size, not an upscale of video pixels."""
    from PIL import Image
    sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "commission")]
    from score import Score
    w, h = clean.size
    k = max(1, min(4, -(-2400 // w)))
    big = clean.convert("RGBA").resize((w * k, h * k), Image.NEAREST)
    layer = Score(project, scene, str(font), face).frame(at, w * k, h * k)[0]
    big.alpha_composite(layer)
    W, H = big.size
    x0, x1 = bar_window(project, at, W)
    # the bar, its rider and a sliver of the picture: at least 3.1 % of the width, and always the whole
    # drawing in this window (a skin whose current slip steps out carries its rider lower)
    ink = layer.crop((x0, 0, x1, H)).getchannel("A").getbbox()
    reach = (ink[3] if place == "top" else H - ink[1]) if ink else 0
    need = min(H, max(round(W * 0.031), reach + round(W * 0.01)))
    trim = round(W * 0.0015)  # inside the cuts, so no corner of a neighbouring slip shows
    x0, x1 = (x0 + trim if x0 > 0 else 0), (x1 - trim if x1 < W else W)
    window = big.crop((x0, 0, x1, H)).convert("RGB")
    if band == "full":
        return need, window
    return to_band(window, need if band is None else band, place)


def to_band(window, band, place):
    """A close-up window cut to BAND rows at the bar's edge of the picture."""
    return window.crop((0, 0, window.width, band) if place == "top" else (0, window.height - band, window.width, window.height))


def closeup(out, film, at, place, font, face):
    project = json.loads((out / "job" / "project.json").read_text(encoding="utf-8"))
    scene = json.loads((out / "scene.json").read_text(encoding="utf-8"))
    draw_closeup(frame_at(film, at), project, scene, at, font, face, place).save(out / "preview-closeup.png")


def free_folder(out):
    """The first of OUT-2, OUT-3, … that does not hold results."""
    k = 2
    while (out.parent / f"{out.name}-{k}").exists() and any((out.parent / f"{out.name}-{k}").iterdir()):
        k += 1
    return out.parent / f"{out.name}-{k}"


# The looks shown by --looks: the five pictures and the quiet one. tape, sprocket, ink, pixel and tabs (trims of
# paper, from 0.9) still work with --skin.
LOOKS = ["paper", "train", "tide", "press", "city", "classic"]
HEAD_SHARE = 0.13   # the label above each close-up, as a share of the sheet width: readable on a phone at any width
# The other two choices, each shown close up in the chosen skin by --looks.
PALETTES = {"vellum": "light, for bright footage (the default)", "original": "smoky and dark, for mixed footage",
            "pastel": "soft colours on a dark ground, for daylight films", "risograph": "punchy print colours, for lively films",
            "neon": "hot colours on midnight, for night scenes", "kiln": "clay, sage and brown, for dark films",
            "transit": "ten far-apart colours, for many chapters", "film": "each chapter coloured from its own frames"}
RIDERS = {"crab": "the default", "loaf": "baking, slow craft", "tram": "trains, city journeys",
          "lantern": "festivals, evening walks", "boat": "sea, rivers, coast", "sprout": "nature, gardens, seasons",
          "bot": "code, study, tech", "runner": "sport, challenges"}
# What sets each skin apart, printed beside its name on the comparison sheets.
LOOK_WORDS = {"paper": "cut-paper slips laid over each other, the default", "classic": "plain slips",
              "tape": "tape with torn ends and two stitched edges", "sprocket": "a film perforation rail",
              "ink": "a wash with a wavering top and a ruled ink line", "pixel": "8-bit cells with stepped corners and a bevel",
              "tabs": "index tabs, the current one steps out",
              "train": "a route map, a train for the playhead", "tide": "a woodcut tide that breaks at the playhead",
              "press": "a line of newspaper type, inked in reverse", "city": "a night street that lights up as it plays"}


def pick_of(a, kind):
    return a.palette if kind == "palette" else a.rider


def looks(film, out, project, font, a, width, height):
    """Every skin on one frame of the creator's own film, in the chosen palette and rider: a sheet
    to choose from before the full render. Nothing here is checked or delivered."""
    from PIL import Image, ImageDraw, ImageFont
    sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "commission")]
    from score import Score
    at = preview_time(project, film, clear_moments(out / "project.json", a.skin, width, font))
    with open(out / "make.log", "w", encoding="utf-8") as log:
        step("sampling the film", [PY, "commission/bard.py", "prepare", film, out / "project.json", "-o", out / "job"], log)
        frame_png = out / "frame.png"
        step("taking one frame", ["ffmpeg", "-v", "error", "-y", "-ss", f"{at:.3f}", "-i", film, "-frames:v", "1",
                                  frame_png], log)
        names = [] if a.names == "auto" else ["--names", a.names]
        jobs = ([("skin", s, s, a.palette, a.rider) for s in LOOKS] + [("palette", v, a.skin, v, a.rider) for v in PALETTES]
                + [("rider", v, a.skin, a.palette, v) for v in RIDERS])

        def make_scene(job):
            kind, v, skin, palette, rider = job
            scene_file = out / f"scene-{kind}-{v}.json"
            return job, scene_file, subprocess.run(
                [PY, "scripts/title_strip.py", "--film", out / "job", "--skin", skin, "--palette", palette, "--rider", rider,
                 "--place", a.place, "--font", font, *names, "-o", scene_file],
                capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT)

        print(f"  drawing {len(LOOKS)} skins, {len(PALETTES)} palettes and {len(RIDERS)} riders …", flush=True)
        workers = min(8, os.cpu_count() or 4)
        scenes = {}
        with ThreadPoolExecutor(workers) as pool:
            for (kind, v, *_), scene_file, p in pool.map(make_scene, jobs):
                log.write(p.stdout + p.stderr)
                if p.returncode:
                    if kind == "skin":
                        raise SystemExit(f"skin {v} failed: {(p.stderr or p.stdout).strip()[-300:]}")
                    print(f"  ({kind} {v} skipped: {(p.stderr or p.stdout).strip()[-160:]})")
                    continue
                scenes[(kind, v)] = json.loads(scene_file.read_text(encoding="utf-8"))
        job_project = json.loads((out / "job" / "project.json").read_text(encoding="utf-8"))
        clean = Image.open(frame_png)
        clean.load()

        def full_width(skin):
            picture = clean.convert("RGBA").resize((width, height))
            picture.alpha_composite(Score(job_project, scenes[("skin", skin)], font, a.face).frame(at, width, height)[0])
            band = max(40, round(width * 0.056))
            return picture.crop((0, 0, width, band) if a.place == "top" else (0, height - band, width, height))

        def close(key):
            return key, draw_closeup(clean, job_project, scenes[key], at, font, a.face, a.place, "full")

        with ThreadPoolExecutor(workers) as pool:
            wide = list(pool.map(full_width, LOOKS))
            closes = dict(pool.map(close, list(scenes)))

        def shared(kind):   # the close-ups of one sheet, cut to one height, the most any of them needs
            keys = [k for k in scenes if k[0] == kind]
            common = max(closes[k][0] for k in keys)
            return {k[1]: to_band(closes[k][1], common, a.place) for k in keys}

        near_skin = shared("skin")
        rows = [(skin, crop, near_skin[skin]) for skin, crop in zip(LOOKS, wide)]
    def label(draw, xy, skin, face):
        # The name, then what sets the skin apart, shrunk to fit the sheet. A strip without names keeps
        # only the edges, so its words would promise details it does not show: name only.
        name = f"--skin {skin}"
        words = "" if a.names == "none" else "   " + LOOK_WORDS[skin]
        room = draw.im.size[0] - 2 * xy[0]
        longest = "--skin sprocket" + ("" if a.names == "none" else "   " + max(LOOK_WORDS.values(), key=len))
        while face.size > 13 and draw.textlength(longest, font=face) > room:   # one size for every row
            face = face.font_variant(size=face.size - 1)
        draw.text(xy, name, font=face, fill="#221B15")
        if words and draw.textlength(name + words, font=face) <= room:
            draw.text((xy[0] + draw.textlength(name, font=face), xy[1]), words, font=face, fill="#7A6A58")

    W = max(1280, min(1600, width))
    caption = ImageFont.truetype(str(font), 22, index=a.face)
    tiles = []
    for skin, img, _ in rows:
        img = img.resize((W, round(img.height * W / img.width)), Image.LANCZOS)
        tile = Image.new("RGB", (W, img.height + 40), "#FFFCF6")
        tile.paste(img.convert("RGB"), (0, 40))
        label(ImageDraw.Draw(tile), (14, 8), skin, caption)
        tiles.append(tile)
    sheet = Image.new("RGB", (W, sum(t.height + 6 for t in tiles)), "#D7C9B4")
    y = 0
    for tile in tiles:
        sheet.paste(tile, (0, y))
        y += tile.height + 6
    sheet.save(out / "looks.png")
    # The same skins close up: the bar around the playhead, drawn large, one under the next.
    CW = max(img.width for _, _, img in rows)
    HEAD = int(CW * HEAD_SHARE + 0.5)   # 101 px on a 775 px sheet; the film reads the sheets with the same rule
    unit = CW / 775

    def head(tile, name, words):   # every close-up sheet's label: the flag, and below it what it is for
        draw = ImageDraw.Draw(tile)
        pad = round(16 * unit)
        draw.text((pad, round(8 * unit)), name, font=ImageFont.truetype(str(font), round(34 * unit), index=a.face), fill="#221B15")
        small = ImageFont.truetype(str(font), round(26 * unit), index=a.face)
        while small.size > 14 and draw.textlength(words, font=small) > tile.width - 2 * pad:
            small = small.font_variant(size=small.size - 1)
        if words:
            draw.text((pad, round(54 * unit)), words, font=small, fill="#7A6A58")
    near = []
    for skin, _, img in rows:
        img = img.resize((CW, round(img.height * CW / img.width)), Image.LANCZOS) if img.width != CW else img
        tile = Image.new("RGB", (CW, img.height + HEAD), "#FFFCF6")
        tile.paste(img, (0, HEAD))
        head(tile, f"--skin {skin}", "" if a.names == "none" else LOOK_WORDS[skin])
        near.append(tile)
    sheet = Image.new("RGB", (CW, sum(t.height + 8 for t in near) - 8), "#D7C9B4")
    y = 0
    for tile in near:
        sheet.paste(tile, (0, y))
        y += tile.height + 8
    sheet.save(out / "looks-closeup.png")

    # Palettes and riders, each close up in the chosen skin: the other two choices, seen before the render.
    fw = clean.size[0]
    BW = fw * max(1, min(4, -(-2400 // fw)))   # the close-up's drawing width, as in draw_closeup
    x0, x1 = bar_window(job_project, at, BW)
    ph = (at / float(job_project["duration"]) * BW - x0) / (x1 - x0)   # the playhead, as a share of a close-up
    for kind, choices in (("palette", PALETTES), ("rider", RIDERS)):
        near = shared(kind)
        drawn = [(v, None) for v in choices if v in near]
        tiles = []
        for v, sc in drawn:
            img = near[v]
            img = img.resize((CW, round(img.height * CW / img.width)), Image.LANCZOS) if img.width != CW else img
            tile = Image.new("RGB", (CW, img.height + HEAD), "#FFFCF6")
            tile.paste(img, (0, HEAD))
            head(tile, f"--{kind} {v}", choices[v])
            tiles.append(tile)
        if kind == "rider":   # riders are small: two to a row, each cropped around the playhead and drawn larger
            cell = (CW - 8) // 2
            cells = []
            for tile, (v, sc) in zip(tiles, drawn):
                bar = tile.crop((0, HEAD, CW, tile.height))
                side = round(bar.height * 1.3)
                x = min(max(0, round(ph * CW) - side // 2), CW - side)
                # from the slip's lower edge (its name would only show cut off) down past the rider
                top, keep = round(bar.height * 0.36), round(bar.height * 0.86)
                side = round((keep - top) * 2.4)
                x = min(max(0, round(ph * CW) - side // 2), CW - side)
                big = bar.crop((x, top, x + side, keep)).resize((cell, round((keep - top) * cell / side)), Image.LANCZOS)
                c = Image.new("RGB", (cell, big.height + HEAD), "#FFFCF6")
                c.paste(big, (0, HEAD))
                head(c, f"--rider {v}", choices[v])
                cells.append(c)
            rows_h = [max(c.height for c in cells[i:i + 2]) for i in range(0, len(cells), 2)]
            sheet = Image.new("RGB", (CW, sum(rows_h) + 8 * (len(rows_h) - 1)), "#D7C9B4")
            for i, c in enumerate(cells):
                sheet.paste(c, ((i % 2) * (cell + 8), sum(rows_h[:i // 2]) + 8 * (i // 2)))
        else:
            sheet = Image.new("RGB", (CW, sum(t.height + 8 for t in tiles) - 8), "#D7C9B4")
            y = 0
            for tile in tiles:
                sheet.paste(tile, (0, y))
                y += tile.height + 8
        sheet.save(out / f"{kind}s-closeup.png")
    extra = "".join(f" --{k} {v}" for k, v, d in (("palette", a.palette, "vellum"), ("rider", a.rider, "crab")) if v != d)
    print(f"\n  {out / 'looks.png'}   every skin at {at:.1f}s, palette {a.palette}, rider {a.rider}")
    print(f"  {out / 'looks-closeup.png'}   the same, the bar around the playhead drawn large")
    print(f"  {out / 'palettes-closeup.png'}, {out / 'riders-closeup.png'}   every palette and rider in --skin {a.skin}")
    print(f"Then: python make.py{extra} {a.film} {a.chapters}   (paper; add --skin NAME for any other look above)")
    return 0


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace") if stream.isatty() else stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__.split("\n\n", 1)[1])
    ap.add_argument("film", type=Path, help="the finished film")
    ap.add_argument("chapters", type=Path, help="YouTube-style timestamps (.txt) or a project (.json)")
    ap.add_argument("-o", "--out", type=Path,
                    help="a new folder for the results (default out/FILM-NAME, then out/FILM-NAME-2, …)")
    ap.add_argument("--skin", default="paper", help="paper (default), train, tide, press, city or classic; also the paper trims tape, sprocket, ink, pixel and tabs")
    ap.add_argument("--palette", default="vellum",
                    help="vellum (default, light and see-through), original, pastel, risograph, neon, vellum, kiln, transit, film (from the frames), or #RRGGBB,…")
    ap.add_argument("--rider", default="crab", help="crab, loaf, tram, lantern, boat, sprout, bot, runner, none, or a rider file")
    ap.add_argument("--names", choices=["auto", "inside", "none"], default="auto",
                    help="write chapter names in the bar; auto decides from how much room each segment has")
    ap.add_argument("--place", choices=["top", "bottom"], default="top", help="edge of the picture (default top, clear of subtitles)")
    ap.add_argument("--overlay-all-key", action="store_true",
                    help="write overlay.mov with every frame a key frame, for editors that refuse delta frames (about ten times larger)")
    ap.add_argument("--font", type=Path, help="font file for the names (found automatically when omitted)")
    ap.add_argument("--face", type=int, default=0, help="face index inside a .ttc collection")
    ap.add_argument("--no-film", action="store_true", help="make the overlay only, skip with-bar.mp4")
    ap.add_argument("--looks", action="store_true",
                    help="in a few seconds, write looks.png: every skin on a frame of your film, then stop")
    a = ap.parse_args(argv)

    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise SystemExit("FFmpeg (ffmpeg and ffprobe) must be on PATH: https://ffmpeg.org/download.html")
    film, chapters = a.film.resolve(), a.chapters.resolve()
    for p in (film, chapters):
        if not p.is_file():
            raise SystemExit(f"not found: {p}")
    out = (a.out or Path("out") / (film.stem + ("-looks" if a.looks else ""))).resolve()
    if out.exists() and any(out.iterdir()):
        if a.out:
            raise SystemExit(f"{out} already holds results; nothing was overwritten. Try -o {free_folder(out)}")
        out = free_folder(out)
    out.mkdir(parents=True, exist_ok=True)

    project = project_from(chapters, film)
    (out / "project.json").write_text(json.dumps(project, ensure_ascii=False, indent=1), encoding="utf-8")
    font = a.font.resolve() if a.font else find_font(project.get("language", "en"))
    n = len(project["chapters"])
    print(f"Progress Bard · {film.name}: {n} chapters over {project['duration']:.1f}s · font {font.name}")
    width, height = film_size(film)
    if a.palette == "vellum":
        edge = edge_brightness(film, float(project["duration"]), a.place)
        if edge < 120:
            print(f"  This film is dark where the bar goes (brightness {edge:.0f} of 255). The default vellum colours are light;"+
                  f" --palette kiln usually sits better on a dark film{'' if a.looks else ' (try --looks first)'}.")
    if a.looks:
        return looks(film, out, project, font, a, width, height)
    report_names(out / "project.json", a.skin, width, font)

    with open(out / "make.log", "w", encoding="utf-8") as log:
        step("sampling the film", [PY, "commission/bard.py", "prepare", film, out / "project.json", "-o", out / "job"], log)
        names = [] if a.names == "auto" else ["--names", a.names]
        step("drawing the bar", [PY, "scripts/title_strip.py", "--film", out / "job", "--skin", a.skin,
                                 "--palette", a.palette, "--rider", a.rider, "--place", a.place,
                                 "--font", font, *names, "-o", out / "scene.json"], log)
        video = [] if a.no_film else ["--video", film]
        step("rendering and checking every cut", [PY, "commission/bard.py", "deliver", out / "job", out / "scene.json",
                                                  "-o", out / "delivery", "--font", font, "--face", str(a.face), *video], log)
        if a.overlay_all_key:   # same pixels (QuickTime Animation is lossless), every frame a key frame
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out / "delivery" / "master.mov"), "-c:v", "qtrle",
                            "-pix_fmt", "argb", "-g", "1", str(out / "overlay.mov")], check=True)
            same = [[l for l in subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-f", "framemd5", "-"], capture_output=True,
                                   text=True, check=True).stdout.splitlines() if not l.startswith("#")] for f in (out / "delivery" / "master.mov", out / "overlay.mov")]
            if same[0] != same[1]:
                sys.exit("overlay.mov with every frame a key frame does not decode to the same pixels; not delivered")
        else:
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
            at = preview_time(project, film, clear_moments(out / "project.json", a.skin, width, font))
            step("saving a preview frame", ["ffmpeg", "-v", "error", "-y", "-ss", f"{at:.3f}", "-i", out / "with-bar.mp4",
                                            "-frames:v", "1", out / "preview.png"], log)
            closeup(out, film, at, a.place, font, a.face)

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
        print(f"  {out / 'preview-closeup.png'}   the bar in that frame, drawn large")
    print(f"  {out / 'overlay.mov'}   the bar alone, with alpha, for an editor")
    print(f"  {out / 'receipt.md'}   what was checked")
    print(f"Change the look: python commission/bard.py desk {out / 'job'} {out / 'scene.json'} -o {out / 'desk.html'}"
          f" --video {film} --font {font}")
    return 0 if receipt["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
