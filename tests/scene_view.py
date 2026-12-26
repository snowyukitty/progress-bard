#!/usr/bin/env python3
"""A windowed render of scene.js (render(..., view)) must equal the same columns of a full render.

    python tests/scene_view.py

The website draws close-ups of a large overlay through `view`, so only the visible columns are
composited. This renders every Title Strip skin at 2600 x 1463 in Chromium, once whole and once
through three windows (the left edge, the middle, the right edge), and compares the pixels of each
window. Shapes and colours must be the same. Skia anti-aliases a path that runs past the canvas
edge a little differently, so the edge pixels of a thin line across the whole window, or of a
glyph, may differ: a window passes with at most 0.5% of its values different (seen 2026-12-27: at
most 0.07%, and at most 128 of 255 on 12 values of one glyph edge). Needs Playwright.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
import title_strip as ts  # noqa: E402
from strip_parts import palettes, skins  # noqa: E402

PAGE = """<!doctype html><meta charset=utf-8><script>SCENE_JS</script><script>
window.check = (project, scene, W, H, t, windows) => {
  const C = BardScene.compile(project, scene, {family: "sans-serif"});
  const full = document.createElement("canvas"); full.width = W; full.height = H;
  BardScene.render(C, full.getContext("2d"), t, W, H);
  const out = [];
  for (const [x, w] of windows) {
    const part = document.createElement("canvas"); part.width = w; part.height = H;
    const g = part.getContext("2d"); g.translate(-x, 0);
    BardScene.render(C, g, t, W, H, {x, w});
    const a = full.getContext("2d").getImageData(x, 0, w, H).data, b = part.getContext("2d").getImageData(0, 0, w, H).data;
    let diff = 0, worst = 0; const cols = new Set();
    for (let i = 0; i < a.length; i++) { const d = Math.abs(a[i] - b[i]); if (d) { diff++; worst = Math.max(worst, d); cols.add((i >> 2) % w); } }
    out.push([x, w, diff, worst, [...cols].sort((p, q) => p - q).slice(0, 12)]);
  }
  return out;
};
</script>"""


def main() -> int:
    from playwright.sync_api import sync_playwright
    project = json.loads((ROOT/"examples"/"films"/"overnight-proof.json").read_text(encoding="utf8"))
    W, H = 2600, 1463
    windows = [[0, 600], [1013, 600], [W - 600, 600]]
    bad, worst_all, share = 0, [0], 0.0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.set_content(PAGE.replace("SCENE_JS", (ROOT/"commission"/"scene.js").read_text(encoding="utf8")))
        for skin in skins.SKINS:
            for place in ("top", "bottom"):
                scene = ts.scene(None, place, "blocks", "inside", "crab", skin=skin, spec=palettes.resolve("kiln"))
                for t in (11.3, 20.9):
                    for x, w, diff, worst, cols in page.evaluate("([p, s, W, H, t, ws]) => check(p, s, W, H, t, ws)",
                                                            [project, scene, W, H, t, windows]):
                        worst_all[0] = max(worst_all[0], worst)
                        share = max(share, diff / (w * H * 4))
                        if diff > 0.005 * w * H * 4:
                            bad += 1
                            print(f"FAIL {skin} {place} t={t} window {x}+{w}: {diff} values differ, worst {worst}, columns {cols}")
        browser.close()
    cases = len(skins.SKINS) * 2 * 2 * len(windows)
    print(f"{'PASS' if not bad else 'FAIL'}  {cases - bad}/{cases} windows match the full render "
          f"(at most {100 * share:.3f}% of a window's values differ; largest difference {worst_all[0]} of 255)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
