#!/usr/bin/env python3
"""Measure how closely the desk preview (commission/scene.js in Chromium) matches the Python host.

The host is the authority for masters. The desk is a preview, so the test reports agreement
rather than demanding identical pixels: overlap of the two alpha channels and mean colour error per
scene and time.

Shapes are judged by coverage IoU, sum(min(a, b)) / sum(max(a, b)) over alpha. The thresholded mask
IoU (alpha > 64) is still reported, but it turns a half-covered edge row into a full disagreement:
the two renderers antialias a fractional edge differently, and on the 15 px narrow strip one such
row is a seventh of the bar (it scored 0.866 for that reason alone). Text-only cases keep their
thresholded limit, since Pillow and the browser draw strokes of different weight.

    python tests/desk_parity.py [--font C:/Windows/Fonts/seguisb.ttf] [--out out/parity]
"""
import argparse
import asyncio
import base64
import json
import sys
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"commission"))
from score import Score, font_file  # noqa: E402

PROJECT = json.loads((ROOT/"examples"/"last-train.json").read_text(encoding="utf8"))
# Two chapters carry bar labels (written for the bar), so every fit case checks that both renderers
# prefer them to the title.
PROJECT["chapters"][2]["bar"] = "Gate"
PROJECT["chapters"][8]["bar"] = "Night ride"
CASES = [
    ("tide.json", json.loads((ROOT/"commission"/"tide.json").read_text(encoding="utf8")), [0.5, 5.1, 12.3, 23.9]),
    ("spans.json", json.loads((ROOT/"commission"/"spans.json").read_text(encoding="utf8")), [0.0, 8.0, 16.25, 24.0]),
    ("geometry-v2", {"version": 2, "band": 160, "controls": {
        "lift": {"type": "number", "label": "Lift", "value": 0.6, "min": 0, "max": 1},
        "ink": {"type": "color", "label": "Ink", "value": "#F0B46A"}},
        "reserve": [{"x": 0.45, "y": 0.85, "w": 0.1, "h": 0.15}],
        "layers": [
            {"draw": "box", "x": 20, "y": 20, "w": 960, "h": 120, "radius": 14, "color": "#101820", "opacity": 0.8},
            {"draw": "curve", "samples": 120, "x": "40+920*s", "y": "90-40*lift*sin(s*tau*3+t)", "weight": 4, "color": "@ink"},
            {"draw": "ellipse", "each": "chapter", "x": "40+920*left-6", "y": 104, "w": 12, "h": 12,
             "color": ["#FFFFFF", "#7FC8A0"], "opacity": "0.4+0.6*(p>=left)"},
            {"draw": "polygon", "points": [["40+920*p-10", 140], ["40+920*p+10", 140], ["40+920*p", 122]], "color": "#FF6B4A"},
            {"draw": "line", "each": 3, "points": [["100+300*i", 30], ["150+300*i", 60]], "weight": 3, "color": "#FFFFFF", "opacity": 0.5}]},
     [1.0, 9.6, 20.0]),
]
EDGE = json.loads((ROOT/"commission"/"baseline"/"edge-rail.json").read_text(encoding="utf8"))
for place in ("bottom", "top"):
    scene = json.loads(json.dumps(EDGE))
    scene["controls"]["place"]["value"] = place
    CASES.append((f"edge-rail-{place}", scene, [0.4, 7.7, 15.05, 23.6]))
# Text alone, so a different fit choice or clip edge in the browser cannot hide behind solid boxes.
CASES.append(("fit-and-clip", {"version": 2, "band": 120, "layers": [
    {"draw": "text", "each": "chapter", "field": "fit", "align": "center", "x": "500*(left+right)", "y": 30,
     "size": 22, "maxWidth": "1000*(right-left)-4", "color": "#FFFFFF"},
    {"draw": "text", "each": "chapter", "field": "fit", "align": "center", "x": "500*(left+right)", "y": 80,
     "size": 22, "maxWidth": "1000*(right-left)-4", "color": "#FFD84D",
     "clipLeft": "1000*left", "clipRight": "1000*p"}]}, [0.4, 7.7, 15.05, 23.6], 0.6))
# Text alone scores lower: browser and Pillow strokes differ in weight, which solid boxes hide elsewhere.
# 0.6 still fails on a wrong field choice or a missing clip. Known: an emoji whose width sits on the
# maxWidth boundary can be chosen by one renderer and not the other (Pillow scales the emoji face).
STRIP = json.loads((ROOT/"commission"/"baseline"/"title-strip.json").read_text(encoding="utf8"))
for place in ("top", "bottom"):
    scene = json.loads(json.dumps(STRIP))
    scene["controls"]["place"]["value"] = place
    CASES.append((f"title-strip-{place}", scene, [0.4, 7.7, 15.05, 23.6]))
sys.path.insert(0, str(ROOT/"scripts"))
from title_strip import scene as title_strip  # noqa: E402
# Without names: the narrow bar, with the crab walking under (top) and over (bottom) it.
CASES.append(("title-strip-narrow-top", title_strip(names="none"), [0.4, 11.6, 23.6]))
CASES.append(("title-strip-narrow-bottom", title_strip(place="bottom", names="none"), [0.2, 11.5, 18.6]))
# Plate style. Dense films: the current-name plate, and the two gestures stirring at their chosen chapters.
CASES.append(("title-strip-current-score", title_strip(["#E9CD92", "#86CEC1"], "top", "plate", "current",
                                                       gesture="score", at=[9]), [11.5, 11.61, 12.0]))
CASES.append(("title-strip-plate-inside", title_strip(style="plate", rider="none"), [3.0, 11.6]))
# Fit with an order: words only, so narrow segments stay blank in both renderers.
CASES.append(("fit-order-words", {"version": 2, "edge": "top", "band": 60, "layers": [
    {"draw": "text", "each": "chapter", "field": "fit", "order": ["title", "short"], "align": "center",
     "x": "500*(left+right)", "y": 24, "size": 18, "maxWidth": "1000*(right-left)-4", "color": "#FFFFFF"}]},
    [0.4, 7.7, 15.05], 0.6))
CASES.append(("title-strip-current-lamp", title_strip(["#F0C779", "#EFA08D"], "bottom", "plate", "current",
                                                      gesture="lamp", at=[13]), [18.6, 18.71, 20.0]))
# 0.9 and 0.11: every skin with its own palette and rider (polygons, curves, clipped shapes, riders
# that repeat per palette colour), with names and narrow, across a cut and a rider's gesture.
from strip_parts import palettes as _palettes  # noqa: E402
for _skin, _pal, _rider in (("tape", "kiln", "loaf"), ("sprocket", "neon", "lantern"),
                            ("ink", "vellum", "sprout"), ("pixel", "pastel", "crab"), ("tabs", "transit", "tram"), ("paper", "kiln", "loaf"),
                            ("classic", "vellum", "runner"), ("train", "transit", "tram"), ("tide", "pastel", "boat"),
                            ("press", "vellum", "none"), ("city", "neon", "lantern")):
    for _names, _times in (("inside", [0.4, 11.5, 11.61, 23.6]), ("none", [7.3, 16.25])):
        CASES.append((f"strip-{_skin}-{_names}", title_strip(None, "top", "blocks", _names, _rider, skin=_skin,
                                                             spec=_palettes.resolve(_pal)), _times))
RIBBON = json.loads((ROOT/"commission"/"baseline"/"phase-ribbon.json").read_text(encoding="utf8"))
for place, label in (("top", "number + name"), ("bottom", "name")):
    scene = json.loads(json.dumps(RIBBON))
    scene["controls"]["place"]["value"] = place
    scene["controls"]["label"]["value"] = label
    if place == "bottom":  # the text modes: coming name before a cut, then a whispered tag
        scene["controls"]["after"]["value"] = "whisper"
        scene["controls"]["next"]["value"] = "show"
        scene["controls"]["hold"]["value"] = 0.8
    CASES.append((f"phase-ribbon-{place}", scene, [0.4, 2.1, 15.05, 23.6]))
W, H = 960, 540


def python_frame(scene, t, font):
    img, _, _ = Score(PROJECT, scene, font, 0).frame(t, W, H)
    return img


async def js_frames(jobs, family):
    from playwright.async_api import async_playwright
    engine = (ROOT/"commission"/"scene.js").read_text(encoding="utf8")
    page_html = f"<!doctype html><meta charset=utf-8><body><script>{engine}</script></body>"
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page()
        await pg.set_content(page_html)
        await pg.evaluate("document.fonts.ready")
        out = await pg.evaluate("""([jobs, project, W, H, family]) => jobs.map(([scene, t]) => {
            const S = BardScene.compile(project, scene, {family});
            const c = document.createElement('canvas'); c.width = W; c.height = H;
            BardScene.render(S, c.getContext('2d'), t, W, H);
            return c.toDataURL('image/png');
        })""", [jobs, PROJECT, W, H, family])
        await b.close()
    return [Image.open(BytesIO(base64.b64decode(u.split(",", 1)[1]))).convert("RGBA") for u in out]


def coverage_iou(a, b):
    x = [*a.getchannel("A").tobytes()]
    y = [*b.getchannel("A").tobytes()]
    top = sum(map(min, x, y))
    bottom = sum(map(max, x, y))
    return top / bottom if bottom else 1.0


def compare(a, b):
    aa, ba = a.getchannel("A"), b.getchannel("A")
    ma = [v > 64 for v in aa.tobytes()]
    mb = [v > 64 for v in ba.tobytes()]
    inter = sum(x and y for x, y in zip(ma, mb))
    union = sum(x or y for x, y in zip(ma, mb))
    iou = inter / union if union else 1.0
    pa, pb = a.load(), b.load()
    err, n = 0, 0
    for y in range(0, H, 2):
        for x in range(0, W, 2):
            p, q = pa[x, y], pb[x, y]
            if p[3] > 200 and q[3] > 200:
                err += sum(abs(p[i] - q[i]) for i in range(3)) / 3
                n += 1
    return iou, (err / n if n else 0.0)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--font", type=Path)
    ap.add_argument("--out", type=Path, default=ROOT/"out"/"parity")
    ap.add_argument("--min-iou", type=float, default=0.90)
    a = ap.parse_args()
    font = font_file(a.font)
    family, style = ImageFont.truetype(str(font), 20).getname()
    css = f'"{family} {style}", "{family}"' if style.lower() != "regular" else f'"{family}"'
    jobs = [(scene, t) for _, scene, times, *_ in CASES for t in times]
    js = asyncio.run(js_frames(jobs, css))
    a.out.mkdir(parents=True, exist_ok=True)
    rows, worst, j, ok = [], 1.0, 0, True
    for name, scene, times, *limit in CASES:
        for t in times:
            py = python_frame(scene, t, font)
            iou, err = compare(py, js[j])
            cover = coverage_iou(py, js[j])
            if limit:
                ok &= iou >= limit[0]
            else:
                worst = min(worst, cover)
            rows.append({"scene": name, "time": t, "coverage_iou": round(cover, 4), "alpha_iou": round(iou, 4),
                         "mean_rgb_error": round(err, 2)})
            pair = Image.new("RGBA", (W, 2 * H), "#202020")
            pair.alpha_composite(py, (0, 0))
            pair.alpha_composite(js[j], (0, H))
            pair.save(a.out/f"{name.replace('.json', '')}-{t:06.2f}.png")
            j += 1
    for r in rows:
        print(f"{r['scene']:<12} t={r['time']:>6}  coverage {r['coverage_iou']:.3f}  mask IoU {r['alpha_iou']:.3f}"
              f"  colour error {r['mean_rgb_error']:.1f}")
    (a.out/"parity.json").write_text(json.dumps(rows, indent=1), encoding="utf8")
    ok = ok and worst >= a.min_iou
    print(f"{'PASS' if ok else 'FAIL'}  worst coverage IoU {worst:.3f} (threshold {a.min_iou}), font {font.name}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
