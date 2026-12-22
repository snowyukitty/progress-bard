#!/usr/bin/env python3
"""Export a job's chapters for the platform's own player, so its bar agrees with the burned-in one.

    python scripts/chapters_export.py PROJECT.json -o OUTDIR [--field title|short]

Writes, without touching any video:
  * youtube.txt      description timestamps ("0:00 Intro"), checked against YouTube's published
                     rules: first at 0:00, at least three chapters, each at least ten seconds;
  * ffmetadata.txt   FFMETADATA1 chapters, to mux with
                     ffmpeg -i film.mp4 -i ffmetadata.txt -map_metadata 1 -map_chapters 1 -codec copy out.mp4
"""
import argparse
import json
import sys
from pathlib import Path


def stamp(sec):
    sec = int(sec)
    h, m, s = sec // 3600, sec // 60 % 60, sec % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def export(project, field="title"):
    chapters, d = project["chapters"], float(project["duration"])
    starts = [float(c["start"]) for c in chapters] + [d]
    problems = []
    if starts[0] != 0:
        problems.append("first chapter must start at 0:00")
    if len(chapters) < 3:
        problems.append("YouTube needs at least three chapters")
    for c, a, b in zip(chapters, starts, starts[1:]):
        if b - a < 10:
            problems.append(f"{c.get('short') or c['title']!r} lasts {b-a:.1f}s; YouTube needs 10s")
    yt = "\n".join(f"{stamp(a)} {c.get(field) or c['title']}" for c, a in zip(chapters, starts)) + "\n"
    meta = [";FFMETADATA1"]
    for c, a, b in zip(chapters, starts, starts[1:]):
        title = str(c.get(field) or c["title"]).replace("=", "\\=").replace(";", "\\;").replace("#", "\\#")
        meta += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={round(a*1000)}", f"END={round(b*1000)}",
                 f"title={title}"]
    return yt, "\n".join(meta) + "\n", problems


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", type=Path)
    ap.add_argument("-o", "--out", type=Path, required=True)
    ap.add_argument("--field", default="title", choices=["title", "short"])
    args = ap.parse_args()
    yt, meta, problems = export(json.loads(args.project.read_text(encoding="utf8")), args.field)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out/"youtube.txt").write_text(yt, encoding="utf8", newline="\n")
    (args.out/"ffmetadata.txt").write_text(meta, encoding="utf8", newline="\n")
    print(args.out/"youtube.txt")
    print(args.out/"ffmetadata.txt")
    for p in problems:
        print("warning:", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
