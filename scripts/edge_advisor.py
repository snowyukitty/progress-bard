#!/usr/bin/env python3
"""Suggest which frame edge a chapter bar should live on, from a job's sampled frames.

    python scripts/edge_advisor.py JOB [--band 0.12] [--json OUT]

Subtitles, lower thirds, tickers and on-screen credits are text: short, high-contrast horizontal
edges. For the top and bottom band of every sampled frame this measures how much of the band is
text-like (strong horizontal gradients on bright-or-dark extremes) and how often the band is busy.
The edge that is busy less often is suggested; ties go to the bottom, where viewers look first,
except for portrait frames, where short-video apps cover the bottom with their own interface.

This is a cheap pixel heuristic, not a reading of the film: it cannot know which words matter, and
a film can move its subtitles. Check the suggestion on the desk.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def busy(strip):
    """Fraction of a band's pixels that look like type or graphics edges."""
    g = np.asarray(strip.convert("L"), dtype=np.float32)
    dx = np.abs(np.diff(g, axis=1))
    return float((dx > 48).mean())


def advise(job, band=0.12, threshold=0.02):
    manifest = json.loads((job/"manifest.json").read_text(encoding="utf8"))
    rows = []
    for s in manifest["samples"]:
        im = Image.open(job/s["file"])
        w, h = im.size
        cut = max(2, round(h*band))
        rows.append({"time": s["time"], "top": busy(im.crop((0, 0, w, cut))),
                     "bottom": busy(im.crop((0, h-cut, w, h)))})
    out = {"band": band, "threshold": threshold, "samples": len(rows)}
    for edge in ("top", "bottom"):
        values = [r[edge] for r in rows]
        out[edge] = {"mean_busy": round(float(np.mean(values)), 4),
                     "busy_share": round(float(np.mean([v > threshold for v in values])), 3)}
    t, b = out["top"]["busy_share"], out["bottom"]["busy_share"]
    src = manifest["source"]
    portrait = src["height"] > src["width"]
    if portrait:
        # Short-video apps put captions, buttons and the account line over the bottom of a portrait
        # frame, so a portrait film starts at the top unless its own top is clearly busier.
        out["suggest"] = "bottom" if b + 0.1 < t else "top"
        out["why"] = "portrait: platform interface covers the bottom"
    else:
        out["suggest"] = "top" if t + 0.1 < b else "bottom"
        out["why"] = "the edge with less text-like detail; ties go to the bottom"
    out["rows"] = rows
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("job", type=Path)
    ap.add_argument("--band", type=float, default=0.12, help="band height as a share of frame height")
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()
    r = advise(args.job, args.band)
    if args.json:
        args.json.write_text(json.dumps(r, indent=1) + "\n", encoding="utf8")
    for edge in ("top", "bottom"):
        print(f"{edge:<7} busy in {r[edge]['busy_share']:.0%} of {r['samples']} samples "
              f"(mean text-like share {r[edge]['mean_busy']:.3f})")
    print(f"suggest: {r['suggest']} ({r['why']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
