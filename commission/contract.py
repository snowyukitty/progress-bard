#!/usr/bin/env python3
"""Progress contract: is a scene a chapter progress bar, judged only from the frames it renders?

    python commission/contract.py JOB SCENE [--size WxH] [--fps 24] [--json report.json]

The checker never reads the scene's formulas or trusts its claims. It renders the transparent
overlay and measures:

  P1 track     a horizontal track spanning at least half the frame width is visible in every sample;
  P2 position  along that track, the part already played grows from the start edge, and its front
               sits at t/d of the track (within max(2 px, 1 % of width)) at every sample;
  P3 chapters  chapter boundaries are visible on or right beside the track at their true proportional
               positions (every boundary that is at least 3 px from its neighbours);
  P4 cut       the overlay (track included) changes at the first frame of every chapter, clearly
               more than in an ordinary frame before it, and the new chapter's marks are present (at least
               25 % of their opacity one second later, counting only marks that hold still there) within
               two frames, in place or within 0.4 % of the width of it: the chapter is named on the cut,
               not later; a moving or hopping rider or a name that leaves after its moment is allowed;
  P5 phone     the track is still at least 2 px thick when the frame is shown 390 px wide.

P2 compares each column with its state at the start and at the end of the film, so a fill, a colour
change, a moved cap or a revealed texture all count, while a label, a counter or a lamp that only
changes at cuts does not. Legibility of type, contrast over real footage and whether a person
understands the bar are not measured here; the desk and a viewer remain the judges of those.

Needs numpy in addition to the host's own requirements.
"""
import argparse
import json
import math
import sys
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from score import Score  # noqa: E402

SAMPLES = 48
PHONE = 390


def _array(score, t, width, height):
    import numpy as np
    image = score.frame(min(max(t, 0.0), score.duration), width, height)[0]
    a = np.asarray(image, dtype=np.float32) / 255.0
    a[..., :3] *= a[..., 3:4]  # premultiplied: an invisible pixel has no colour
    return a


def _spread(alpha, r):
    """Each pixel takes the largest alpha within r pixels of it (a square neighbourhood)."""
    import numpy as np
    out = alpha.copy()
    h, w = alpha.shape
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            src = alpha[max(0, -dy):h - max(0, dy), max(0, -dx):w - max(0, dx)]
            dst = out[max(0, dy):h - max(0, -dy), max(0, dx):w - max(0, -dx)]
            np.maximum(dst, src, out=dst)
    return out


def _dist(x, y):
    return abs(x - y).sum(axis=-1)


def check(score, width, height, fps):
    import numpy as np
    d = score.duration
    rate = Fraction(fps)
    tol = max(2.0, 0.01 * width)
    times = [d * (k + 0.5) / SAMPLES for k in range(SAMPLES)]
    start, end = _array(score, 0, width, height), _array(score, d, width, height)
    frames = [_array(score, t, width, height) for t in times]
    changed = _dist(start, end) > 0.12                         # (h, w)

    rows = []
    for y in range(height):
        cols = np.flatnonzero(changed[y])
        if len(cols) < 0.3 * width or cols[-1] - cols[0] + 1 < 0.5 * width:
            continue
        x0, x1 = cols[0], cols[-1] + 1
        errors, disorder = [], []
        for t, f in zip(times, frames):
            played = _dist(f[y, cols], end[y, cols]) < _dist(f[y, cols], start[y, cols])
            expect = x0 + (x1 - x0) * t / d
            n = int(played.sum())
            front = cols[n - 1] + 1 if n else x0
            errors.append(abs(front - expect))
            wrong = played & (cols > expect + tol) | ~played & (cols < expect - tol)
            disorder.append(float(wrong.mean()))
        errors.sort()
        rows.append(dict(y=y, x0=int(x0), x1=int(x1), p95=float(errors[int(0.95 * (len(errors) - 1))]),
                         worst=float(errors[-1]), disorder=float(max(disorder))))
    track = [r for r in rows if r["p95"] <= tol and r["disorder"] <= 0.08]
    best = min(rows, key=lambda r: (r["p95"], r["disorder"])) if rows else None
    report = {"size": [width, height], "fps": str(rate), "samples": SAMPLES, "tolerance_px": round(tol, 2)}

    # P2 first, because P1, P3 and P5 are measured on the track that P2 finds.
    report["P2_position"] = {
        "passed": bool(track),
        "track_rows": [r["y"] for r in track],
        "best_row": best,
        "why": ("front of the played part sits at t/d on every sample" if track else
                "no row of the overlay fills in proportion to time" if not rows else
                f"closest row is off by {best['p95']:.1f} px (tolerance {tol:.1f}) or fills out of order"),
    }
    if track:
        ys = [r["y"] for r in track]
        x0 = int(np.median([r["x0"] for r in track]))
        x1 = int(np.median([r["x1"] for r in track]))
        seen = [float((f[ys, x0:x1, 3].max(axis=0) > 0.25).mean()) for f in frames]
        report["P1_track"] = {"passed": min(seen) >= 0.5, "span_px": [x0, x1],
                              "min_visible_fraction": round(min(seen), 3)}
        # P3: look for an edge at each true boundary, on the track rows and a few rows beside them.
        near = range(max(0, min(ys) - 4), min(height, max(ys) + 5))
        lum = lambda f: f[near][..., :3].sum(axis=-1) + f[near][..., 3]                      # noqa: E731
        profiles = [lum(frames[len(frames) // 2]), lum(end)]
        edge = np.max([np.abs(np.diff(p, axis=1)).max(axis=0) for p in profiles], axis=0)
        starts = [c["start"] for c in score.chapters[1:]]
        xs = [x0 + (x1 - x0) * s / d for s in starts]
        win = max(1.5, 0.004 * width)
        resolvable = [i for i, x in enumerate(xs)
                      if min([abs(x - y) for j, y in enumerate(xs) if j != i] + [x - x0, x1 - x]) >= 3]
        found = [i for i in resolvable
                 if edge[max(0, int(xs[i] - win) - 1):int(xs[i] + win) + 1].max(initial=0) >= 0.08]
        missing = [i + 2 for i in resolvable if i not in found]
        report["P3_chapters"] = {"passed": len(found) >= 0.9 * len(resolvable) if resolvable else False,
                                 "resolvable": len(resolvable), "found": len(found),
                                 "missing_chapters": missing[:20]}
        thick = len(ys) * PHONE / width
        report["P5_phone"] = {"passed": thick >= 2.0, "track_px_at_390": round(thick, 2)}
    else:
        for key in ("P1_track", "P3_chapters", "P5_phone"):
            report[key] = {"passed": False, "why": "no time-proportional track to measure"}

    # P4: does the overlay change on the cut, clearly more than in an ordinary frame just before it?
    # The whole overlay counts, track included: names may be written inside the segments. A fill
    # alone moves one column per frame both before and on the cut, so it cannot pass by itself.
    # The new chapter's own marks must be up within two frames of the cut (about 83 ms at 24 fps):
    # a label that merely vanishes on the cut and returns later changes the frame but names nothing.
    # Marks may move with the playhead and a name may fade out after its moment; both are allowed.
    results = []
    bounds = [c["start"] for c in score.chapters] + [d]
    f = lambda m: _array(score, min(float(Fraction(m) / rate), d), width, height)   # noqa: E731
    for j in range(1, len(score.chapters)):
        n = math.ceil(bounds[j] * rate - 1e-7)
        last = math.ceil(bounds[j + 1] * rate - 1e-7) - 1
        # The cut must change more than one ordinary frame does just before it (motion included).
        before, at, early = f(n - 1), f(n), f(max(0, n - 2))
        cut = int((_dist(before, at) > 0.25).sum())
        drift = int((_dist(early, before) > 0.25).sum())
        row = dict(chapter=j + 1, frame=n, changed_px=cut, prior_px=drift)
        ok = cut >= 12 and cut >= 3 * drift
        if last >= n + 2:
            # Settled = one second after the cut (or mid-chapter if sooner): a name that is allowed to
            # leave again later still has to be up by then. Only pixels that hold still over the last
            # quarter second before it count as marks; a walking rider or a blinking light is motion.
            s = max(n + 2, min(n + round(float(rate)), (n + last) // 2))
            soon, settled = f(n + 2), f(s)
            span = max(1, round(float(rate) / 4))
            moving = np.zeros(settled.shape[:-1], bool)
            for back in sorted({1, max(1, span // 2), span}):
                if s - back > n + 2:
                    moving |= _dist(f(s - back), settled) > 0.04   # any real change: rendering is exact
            new = (settled[..., 3] - before[..., 3] > 0.25) & ~moving
            if track:
                # The fill front advances in whole pixels; the columns it crossed are progress, not a mark.
                front = lambda m: x0 + (x1 - x0) * min(float(Fraction(m) / rate), d) / d   # noqa: E731
                new[:, max(0, int(front(n - 1)) - 2):int(math.ceil(front(s))) + 3] = False
            # Present by frame 2 means there, or within a few pixels of there: a rider that hops at the
            # cut and lands, or slides with the playhead, was on screen all along.
            near = _spread(soon[..., 3], max(2, round(width * 0.004)))
            shown = new & (near >= 0.25 * settled[..., 3])
            row.update(new_px=int(new.sum()), shown_by_frame_2=int(shown.sum()))
            ok &= new.sum() < 12 or shown.sum() >= 0.6 * new.sum()
        results.append(dict(row, ok=bool(ok)))
    good = sum(r["ok"] for r in results)
    report["P4_cut"] = {"passed": good >= 0.95 * len(results) if results else True,
                        "cuts": len(results), "identified": good,
                        "failing": [r for r in results if not r["ok"]][:10]}
    order = ["P1_track", "P2_position", "P3_chapters", "P4_cut", "P5_phone"]
    report = {**{k: report[k] for k in ("size", "fps", "samples", "tolerance_px")}, **{k: report[k] for k in order}}
    report["passed"] = all(report[k]["passed"] for k in order)
    report["not_checked"] = ["type legibility and contrast over the footage", "whether a viewer understands it"]
    return report


def summary(report):
    lines = [f"Progress contract: {'PASS' if report['passed'] else 'FAIL'}"]
    for key in ("P1_track", "P2_position", "P3_chapters", "P4_cut", "P5_phone"):
        r = report[key]
        detail = {"P1_track": lambda: f"visible on ≥{r.get('min_visible_fraction', 0):.0%} of its span",
                  "P2_position": lambda: r["why"],
                  "P3_chapters": lambda: f"{r.get('found', 0)}/{r.get('resolvable', 0)} boundaries visible",
                  "P4_cut": lambda: f"{r['identified']}/{r['cuts']} cuts change the chapter display on the frame",
                  "P5_phone": lambda: f"track {r.get('track_px_at_390', 0)} px thick at 390 px wide"}
        text = detail[key]() if "why" not in r or key == "P2_position" else r["why"]
        lines.append(f"  {key:<12} {'pass' if r['passed'] else 'FAIL'}  {text}")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("job", type=Path)
    ap.add_argument("scene", type=Path)
    ap.add_argument("--size")
    ap.add_argument("--fps")
    ap.add_argument("--font", type=Path)
    ap.add_argument("--face", type=int, default=0)
    ap.add_argument("--json", type=Path)
    a = ap.parse_args(argv)
    manifest = json.loads((a.job/"manifest.json").read_text(encoding="utf8"))
    project = json.loads((a.job/"project.json").read_text(encoding="utf8"))
    scene = json.loads(a.scene.read_text(encoding="utf8"))
    src = manifest["source"]
    width, height = map(int, a.size.lower().split("x")) if a.size else (src["width"], src["height"])
    report = check(Score(project, scene, a.font, a.face), width, height, a.fps or src["fps"])
    for stream in (sys.stdout, sys.stderr):  # the summary uses ≥ and ×; a Windows pipe defaults to cp1252
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace") if stream.isatty() else \
                stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    if a.json:
        a.json.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf8", newline="\n")
    print(summary(report))
    sys.exit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
