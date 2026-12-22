#!/usr/bin/env python3
"""Take each chapter's colour from the film itself, at one perceptual lightness.

    python scripts/film_palette.py JOB [--lightness 0.80] [--chroma 0.11] [--json OUT]

For every chapter, the job's sampled frames inside it are read; colourful pixels (enough
saturation and value) vote for their hue, weighted by saturation. The winning hue is the
chapter's own colour: amber for a fire, blue for a night sky, green for a market screen.
It is then placed at a fixed OKLCH lightness and chroma, so every segment has the same
weight on screen and the same contrast with dark text, whatever the footage looked like.
A chapter with too few colourful pixels (a grey interview, a black title) keeps a warm
neutral instead of an accidental hue. A film of one colour family would give every stage the
same hue, so neighbours closer than --separation degrees are pushed apart along the way they
already lean, by at most --nudge degrees (then a small step in lightness): the stages stay
distinguishable and the colours stay the film's own family.

The plate and the unplayed track take the film's overall hue too, as a near-black (L 0.22)
and a quiet mid tone (L 0.50) with almost no chroma. The last line is the palette for
--palette, or with --args the full --palette/--plate/--rest arguments for title_strip.py.
"""
import argparse
import colorsys
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def oklch_to_hex(L, C, h_deg):
    a, b = C*math.cos(math.radians(h_deg)), C*math.sin(math.radians(h_deg))
    l_ = (L + 0.3963377774*a + 0.2158037573*b) ** 3
    m_ = (L - 0.1055613458*a - 0.0638541728*b) ** 3
    s_ = (L - 0.0894841775*a - 1.2914855480*b) ** 3
    lin = (4.0767416621*l_ - 3.3077115913*m_ + 0.2309699292*s_,
           -1.2684380046*l_ + 2.6097574011*m_ - 0.3413193965*s_,
           -0.0041960863*l_ - 0.7034186147*m_ + 1.7076147010*s_)
    def enc(x):
        x = min(1.0, max(0.0, x))
        return 12.92*x if x <= 0.0031308 else 1.055*x ** (1/2.4) - 0.055
    return "#" + "".join(f"{round(enc(x)*255):02X}" for x in lin)


def srgb_to_oklch_hue(rgb):
    """OKLab hue in degrees of an sRGB colour (0–255 floats)."""
    def dec(c):
        c /= 255
        return c/12.92 if c <= 0.04045 else ((c + 0.055)/1.055) ** 2.4
    r, g, b = (dec(float(x)) for x in rgb)
    l = (0.4122214708*r + 0.5363325363*g + 0.0514459929*b) ** (1/3)
    m = (0.2119034982*r + 0.6806995451*g + 0.1073969566*b) ** (1/3)
    s = (0.0883024619*r + 0.2817188376*g + 0.6299787005*b) ** (1/3)
    A = 1.9779984951*l - 2.4285922050*m + 0.4505937099*s
    B = 0.0259040371*l + 0.7827717662*m - 0.8086757660*s
    return math.degrees(math.atan2(B, A)) % 360


def chapter_hue(frames):
    """Saturation-weighted dominant hue of the colourful pixels, or None when there are too few."""
    votes = np.zeros(36)
    sums = np.zeros((36, 3))
    total = 0
    for im in frames:
        arr = np.asarray(im.convert("RGB").resize((160, 90)), dtype=np.float32)
        px = arr.reshape(-1, 3)
        mx, mn = px.max(1), px.min(1)
        sat = np.where(mx > 0, (mx - mn)/np.maximum(mx, 1), 0)
        keep = (sat > 0.28) & (mx > 60)
        total += px.shape[0]
        if not keep.any():
            continue
        hsv = np.array([colorsys.rgb_to_hsv(*(p/255)) for p in px[keep][::3]])
        bins = (hsv[:, 0]*36).astype(int) % 36
        w = sat[keep][::3]
        np.add.at(votes, bins, w)
        np.add.at(sums, bins, px[keep][::3]*w[:, None])
    if votes.sum() < 0.01*total/3:
        return None
    # Smooth over neighbouring bins so one hue split across two bins still wins.
    smooth = votes + 0.5*np.roll(votes, 1) + 0.5*np.roll(votes, -1)
    k = int(smooth.argmax())
    idx = [(k - 1) % 36, k, (k + 1) % 36]
    rgb = sums[idx].sum(0)/max(votes[idx].sum(), 1e-6)
    return srgb_to_oklch_hue(rgb)


def palette(job, lightness=0.80, chroma=0.11, min_sep=18.0, max_nudge=25.0):
    manifest = json.loads((job/"manifest.json").read_text(encoding="utf8"))
    project = json.loads((job/"project.json").read_text(encoding="utf8"))
    starts = [c["start"] for c in project["chapters"]] + [project["duration"]]
    rows = []
    for i, ch in enumerate(project["chapters"]):
        a, b = starts[i], starts[i + 1]
        # Frames well inside the chapter: skip the first 0.3 s, where a dissolve may still show the last one.
        inside = [s for s in manifest["samples"] if a + min(0.3, (b - a)/3) <= s["time"] < b]
        frames = [Image.open(job/s["file"]) for s in inside]
        hue = chapter_hue(frames) if frames else None
        rows.append({"chapter": i + 1, "short": ch.get("short") or ch["title"], "frames": len(frames),
                     "hue": None if hue is None else round(hue, 1)})
    out, prev = [], None
    for r in rows:
        if r["hue"] is None:
            # Warm neutral; a run of neutrals alternates a step in lightness so the stages still part.
            L = lightness - 0.07 if out and rows[len(out) - 1]["hue"] is None and \
                rows[len(out) - 1]["lightness"] == lightness else lightness
            r.update(colour=oklch_to_hex(L, 0.03, 70), lightness=L, nudge=0.0)
            prev = None
            out.append(r["colour"])
            continue
        hue, L = r["hue"], lightness
        if prev is not None:
            diff = (hue - prev + 180) % 360 - 180
            if abs(diff) < min_sep:
                # Push away from the previous chapter, the way it already leans, at most max_nudge.
                sign = 1 if diff >= 0 else -1
                want = sign*(min_sep - abs(diff))
                step = max(-max_nudge, min(max_nudge, want))
                hue = (hue + step) % 360
                if abs(step) < abs(want):
                    L = lightness - 0.06   # still close: a small step in lightness finishes the job
        r.update(colour=oklch_to_hex(L, chroma, hue), lightness=L, nudge=round((hue - r["hue"] + 180) % 360 - 180, 1))
        prev = hue
        out.append(r["colour"])
    return out, rows


def tones(job):
    """The film's overall hue as a near-black plate and a quiet mid tone for the unplayed track."""
    manifest = json.loads((job/"manifest.json").read_text(encoding="utf8"))
    hue = chapter_hue([Image.open(job/s["file"]) for s in manifest["samples"]])
    hue = 60 if hue is None else hue
    return oklch_to_hex(0.22, 0.018, hue), oklch_to_hex(0.50, 0.025, hue)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("job", type=Path)
    ap.add_argument("--lightness", type=float, default=0.80, help="OKLCH L for every chapter (0–1)")
    ap.add_argument("--chroma", type=float, default=0.11, help="OKLCH C for every chapter")
    ap.add_argument("--separation", type=float, default=18, help="minimum hue step between neighbours")
    ap.add_argument("--nudge", type=float, default=25, help="largest change to a measured hue")
    ap.add_argument("--json", type=Path)
    ap.add_argument("--args", action="store_true", help="print the last line as title_strip.py arguments")
    args = ap.parse_args()
    colours, rows = palette(args.job, args.lightness, args.chroma, args.separation, args.nudge)
    if args.json:
        args.json.write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    for r in rows:
        hue = "neutral" if r["hue"] is None else f"{r['hue']:5.1f}°"
        nudge = f" ({r['nudge']:+.0f}°)" if abs(r.get("nudge") or 0) >= 0.5 else ""
        print(f"{r['chapter']:>3} {r['short'][:18]:<18} {r['frames']:>2} frames  {hue:>8}{nudge:<8} {r['colour']}")
    plate, rest = tones(args.job)
    print(f"plate {plate}  rest {rest}")
    print(f'--palette "{",".join(colours)}" --plate "{plate}" --rest "{rest}"' if args.args else ",".join(colours))
    return 0


if __name__ == "__main__":
    sys.exit(main())
