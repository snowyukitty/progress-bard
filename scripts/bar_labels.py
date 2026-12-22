#!/usr/bin/env python3
"""See what a Title Strip will write in each chapter's segment, and give chapters precise bar labels.

    python scripts/bar_labels.py JOB|PROJECT.json [--style blocks|plate] [--tall 16] [--width 1920] [--font F]
    python scripts/bar_labels.py JOB --template labels.tsv           # a sheet to fill in, one row per chapter
    python scripts/bar_labels.py PROJECT.json --apply labels.tsv     # store its bar labels in the project
    python commission/bard.py prepare FILM PROJECT.json -o NEW_JOB   # then prepare the job again

Bar labels belong to the source project, not to a prepared job (a job refuses a changed project).

A name in the bar helps only if a first-time viewer understands it at a glance. A segment that can
show only a number, or nothing, adds a mark to decode, and so does a poetic title ("Where the
water goes", "A quiet hour") that the film explains only later. Two remedies, both kept here:

  * write a bar label: a chapter's optional "bar" field, a short plain phrase for the bar itself
    ("Tide tables", "Night shift"). Field fit tries it before the title, so the film's own
    titles stay untouched for chapter lists and YouTube;
  * or show no text: the narrow strip (title_strip.py --names none) keeps colour, cuts and the
    rider, and lets the film name its own chapters.

The report says, per chapter, how much room the segment has and what will be written: the bar
label, the title or the short name (a word), the number, or nothing. When more than a quarter of the
chapters get no word, it recommends the narrow strip until bar labels are written.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"commission"))

# Name size and side room of each Title Strip style, in units of the strip height bh (see title_strip.py).
STYLES = {"blocks": {"size": 0.56, "pad": lambda bh, g: 6 + g, "tall": 16},
          "plate": {"size": 0.48, "pad": lambda bh, g: 0.44*bh, "tall": 25}}


def project_file(path):
    path = Path(path)
    return path/"project.json" if path.is_dir() else path


def audit(job, style="blocks", tall=None, width=1280, font=None):
    """One row per chapter: room in px, what fits ('bar', 'title', 'short', 'number' or ''), the text.

    job: a job folder or a project JSON file."""
    from PIL import ImageFont
    from score import font_file
    project = json.loads(project_file(job).read_text(encoding="utf8"))
    chapters, d = project["chapters"], project["duration"]
    spec = STYLES[style]
    bh = tall or spec["tall"]
    # Measure exactly as the host draws: its canvas is supersampled (factor = aa*width/1000) and
    # every length is rounded to whole canvas pixels.
    band = round(width*60/1000)
    aa = 2 if width*band <= 2400000 else 1
    factor = aa*width/1000
    face = ImageFont.truetype(str(font_file(font)), max(1, round(spec["size"]*bh*factor)))
    rows = []
    for k, c in enumerate(chapters):
        end = chapters[k + 1]["start"] if k + 1 < len(chapters) else d
        g = 1.2 if k else 0
        limit = round(((end - c["start"])/d*1000 - spec["pad"](bh, g))*factor)
        shows, text = "", ""
        for key, value in (("bar", c.get("bar")), ("title", c.get("title")), ("short", c.get("short")),
                           ("number", f"{k + 1:02d}")):
            value = " ".join((value or "").split())
            if value and face.getlength(value) <= limit:
                shows, text = key, value
                break
        rows.append({"chapter": k + 1, "start": c["start"], "title": c.get("title", ""), "bar": c.get("bar", ""),
                     "room": round(limit/aa), "chars": max(0, int(limit/(0.55*face.size))),
                     "shows": shows, "text": text})
    return rows


def recommend(rows):
    """'inside' when at least three quarters of the chapters show a word, else 'none'."""
    blind = sum(1 for r in rows if r["shows"] in ("number", ""))
    return ("none" if blind > len(rows)/4 else "inside"), blind


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("job", type=Path, help="a job folder or a project JSON file")
    ap.add_argument("--style", default="blocks", choices=sorted(STYLES))
    ap.add_argument("--tall", type=float, help="strip height in thousandths of width (default per style)")
    ap.add_argument("--width", type=int, default=1280,
                    help="frame width to measure at (text hinting makes widths differ slightly by size)")
    ap.add_argument("--font", help="the font the film will be rendered with")
    ap.add_argument("--template", type=Path, help="write a TSV sheet: chapter, start, room, title, bar")
    ap.add_argument("--apply", type=Path, help="read a filled TSV sheet and store its bar labels")
    args = ap.parse_args()
    target = project_file(args.job)
    if args.apply:
        if (target.parent/"manifest.json").exists():
            ap.error("bar labels go in the source project file, not in a prepared job: "
                     "--apply them to PROJECT.json, then run bard.py prepare again")
        project = json.loads(target.read_text(encoding="utf8"))
        with args.apply.open(encoding="utf8", newline="") as f:
            sheet = {int(r["chapter"]): (r.get("bar") or "").strip() for r in csv.DictReader(f, delimiter="\t")}
        for k, c in enumerate(project["chapters"]):
            label = sheet.get(k + 1)
            if label is None:
                continue
            if label:
                c["bar"] = label
            else:
                c.pop("bar", None)
        target.write_text(json.dumps(project, ensure_ascii=False, indent=1) + "\n", encoding="utf8", newline="\n")
        print(f"stored {sum(1 for c in project['chapters'] if c.get('bar'))} bar labels in {target}")
    rows = audit(args.job, args.style, args.tall, args.width, args.font)
    if args.template:
        with args.template.open("w", encoding="utf8", newline="") as f:
            w = csv.DictWriter(f, ["chapter", "start", "chars", "title", "bar"], delimiter="\t", extrasaction="ignore",
                               lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        print(f"wrote {args.template}: fill the bar column (about `chars` characters fit), then --apply it")
    print(f"{'#':>3}  {'room':>5}  shows   text")
    for r in rows:
        mark = {"bar": "bar", "title": "title", "short": "short", "number": "NUMBER", "": "BLANK"}[r["shows"]]
        print(f"{r['chapter']:>3}  {r['room']:>4}px  {mark:<6}  {r['text'] or '-'}")
    names, blind = recommend(rows)
    print(f"{blind} of {len(rows)} chapters show no word -> names {names}"
          + ("  (write bar labels, or keep the narrow strip)" if names == "none" else ""))


if __name__ == "__main__":
    main()
