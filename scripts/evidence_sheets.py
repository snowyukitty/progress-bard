#!/usr/bin/env python3
"""Build compact visual evidence for a sealed author: phone-size tiles and motion strips from proofs.

    python scripts/evidence_sheets.py phone OUT.png --label A proof-a.mp4@14,25 --label B proof-b.mp4@...
    python scripts/evidence_sheets.py strip OUT.png --from 29.0 --to 30.5 --every 2 A=proof-a.mp4@24 B=proof-b.mp4@24
"""
import argparse
import subprocess
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont

FONT = ImageFont.load_default(size=13)


def grab(movie, t, width):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.6f}", "-i", movie, "-frames:v", "1",
                          "-vf", f"scale={width}:-2:flags=area", "-f", "image2pipe", "-c:v", "png", "pipe:1"],
                         capture_output=True, check=True).stdout
    return Image.open(BytesIO(raw)).convert("RGB")


def sheet(rows, tile_w, out, title):
    """rows: list of (row label, [(image, caption)])."""
    cols = max(len(r[1]) for r in rows)
    th = rows[0][1][0][0].height
    W = 90 + cols * (tile_w + 8)
    H = 34 + len(rows) * (th + 26)
    s = Image.new("RGB", (W, H), "#121316")
    d = ImageDraw.Draw(s)
    d.text((10, 10), title, fill="#f2eed6", font=FONT)
    for r, (label, tiles) in enumerate(rows):
        y = 34 + r * (th + 26)
        d.text((10, y + th // 2 - 7), label, fill="#f0b46a", font=FONT)
        for c, (img, cap) in enumerate(tiles):
            x = 90 + c * (tile_w + 8)
            s.paste(img, (x, y))
            d.text((x, y + th + 4), cap, fill="#a8a294", font=FONT)
    s.save(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["phone", "strip"])
    ap.add_argument("out")
    ap.add_argument("takes", nargs="+", help="LABEL=movie.mp4@start_seconds")
    ap.add_argument("--times", help="comma separated film times for phone mode")
    ap.add_argument("--from", dest="a", type=float)
    ap.add_argument("--to", dest="b", type=float)
    ap.add_argument("--fps", type=float, default=24)
    ap.add_argument("--every", type=int, default=2)
    ap.add_argument("--width", type=int, default=390)
    ap.add_argument("--title", default="")
    a = ap.parse_args()
    rows = []
    for spec in a.takes:
        label, rest = spec.split("=", 1)
        movie, start = rest.rsplit("@", 1)
        start = float(start)
        if a.mode == "phone":
            times = [float(x) for x in a.times.split(",")]
        else:
            n = round((a.b - a.a) * a.fps)
            times = [a.a + j / a.fps for j in range(0, n + 1, a.every)]
        rows.append((label, [(grab(movie, t - start + 0.5 / a.fps, a.width), f"{t:.3f}s") for t in times]))
    sheet(rows, a.width, a.out, a.title)


if __name__ == "__main__":
    main()
