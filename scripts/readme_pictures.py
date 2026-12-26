#!/usr/bin/env python3
"""Build the README pictures (docs/media/readme-*.png) from the bundled example films, in the
website's look. Needs FFmpeg, Playwright (Chromium) and a font for the bar labels.

    python scripts/readme_pictures.py --font C:/Windows/Fonts/seguisb.ttf

It runs `make.py --looks` on the bright example (Low Tide Survey) and draws each picture from those
scenes with the master renderer (commission/score.py), the dark example from the same chapters
pipeline. Bars are drawn at the size they are shown, never enlarged from a smaller picture. All
sources are synthetic films made by code, so the pictures are safe to publish.
"""
import argparse
import base64
import functools
import http.server
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "commission"), str(ROOT / "scripts")]
from score import Score  # noqa: E402

FILMS = ROOT / "examples" / "films"
MEDIA = ROOT / "docs" / "media"
AT = 25.2   # the bright film: the playhead has just entered "Finding: shelter from waves, not shade"
LOOKS = [("paper", "Paper", "Cut-paper slips, each laid over the last. The default.", "#FFA791"),
         ("train", "Last Train", "A route map. The train is the playhead.", "#68E3AC"),
         ("tide", "Undertow", "A tide that breaks where you are.", "#73D9FF"),
         ("press", "Extra!", "One line of type, inked as it plays.", "#FFE66A"),
         ("city", "Night Shift", "A street whose windows light up in turn.", "#B4A0FF"),
         ("classic", "Classic", "Plain blocks.", "#D5DEEE")]
PALETTES = [("vellum", "light, for bright footage (the default)"), ("original", "smoky and dark, for mixed footage"),
            ("pastel", "soft colours on a dark ground"), ("risograph", "punchy print colours"),
            ("neon", "hot colours on midnight"), ("kiln", "clay, sage and brown, for dark films"),
            ("transit", "ten far-apart colours"), ("film", "each chapter from its own frames")]
RIDERS = [("crab", "the default"), ("loaf", "baking, slow craft"), ("tram", "trains, city journeys"),
          ("lantern", "festivals, evening walks"), ("boat", "sea, rivers, coast"), ("sprout", "nature, gardens"),
          ("bot", "code, study, tech"), ("runner", "sport, challenges")]

CSS = """
@font-face { font-family: "Barlow Condensed"; font-weight: 800; src: url("site/fonts/barlow-condensed-800.woff2"); }
@font-face { font-family: "Bard Sans"; font-weight: 400 700; src: url("site/fonts/bard-sans.woff2"); }
@font-face { font-family: "Bard Mono"; font-weight: 500; src: url("site/fonts/bard-mono-500.woff2"); }
* { box-sizing: border-box; border-radius: 0; margin: 0; }
body { background: #2349DE; color: #F4F9FF; font: 400 20px/1.4 "Bard Sans", sans-serif; padding: 64px 80px; }
h1 { font: 800 72px/.95 "Barlow Condensed", sans-serif; }
p.lead { font-size: 24px; margin-top: 14px; max-width: 1000px; }
code, .flag { font: 500 1em "Bard Mono", monospace; }
img { display: block; }
.mark { display: flex; align-items: center; gap: 12px; font: 800 30px "Barlow Condensed", sans-serif; margin-bottom: 26px; }
"""
MARK = ('<span class="mark"><svg viewBox="0 0 44 18" width="52" height="21"><path d="M0 4h12v10H0z" fill="#FFA791"/>'
        '<path d="M12 4h9v10h-9z" fill="#68E3AC"/><path d="M21 4h8v10h-8z" fill="#73D9FF"/>'
        '<path d="M29 4h15v10H29z" fill="#F4F9FF" opacity=".28"/><path d="M28 0h2.4v18H28z" fill="#F23857"/></svg>'
        'Progress Bard</span>')


def frame(film: Path, t: float, w: int, h: int) -> Image.Image:
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(film), "-frames:v", "1",
                                   "-vf", f"scale={w}:{h}:flags=neighbor", "-f", "image2pipe", "-vcodec", "png", "-"])
    return Image.open(io.BytesIO(raw)).convert("RGBA")


def draw(film, project, scene, font, t, w=3840, h=2160):
    """The film's frame at t with the bar drawn over it, at w x h (the bar drawn at that size)."""
    im = frame(film, t, w, h)
    im.alpha_composite(Score(project, scene, font).frame(t, w, h)[0])
    return im.convert("RGB")


def around(im, t, d, cw, ch, lead=0.42, top=0):
    """A cw x ch window of im from `top`, the playhead at `lead` of its width (lead=None: the window
    ends where the film ends, so the last chapter is whole)."""
    x = im.width - cw if lead is None else min(max(0, round(im.width * t / d - lead * cw)), im.width - cw)
    return im.crop((x, top, x + cw, top + ch))


def uri(im) -> str:
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


class Shooter:
    def __init__(self):
        from playwright.sync_api import sync_playwright

        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT)))
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.pw = sync_playwright().start()
        self.browser = self.pw.chromium.launch()

    def shoot(self, name, body, width=1600):
        page = self.browser.new_page(viewport={"width": width, "height": 400}, device_scale_factor=1)
        # open a page of the local server first: web fonts load only from the page's own origin
        page.goto(f"http://127.0.0.1:{self.srv.server_address[1]}/LICENSE")
        page.set_content(f'<!doctype html><html lang="en"><head><meta charset="utf-8"><style>{CSS}</style></head>'
                         f'<body>{body}</body></html>')
        page.evaluate("Promise.all([...document.fonts].map(f => f.load()))")
        bad = page.evaluate("[...document.fonts].filter(f => f.status !== 'loaded').map(f => f.family)")
        if bad:
            raise SystemExit(f"fonts did not load: {bad}")
        page.wait_for_timeout(400)
        out = MEDIA / f"{name}.png"
        page.screenshot(path=str(out), full_page=True)
        page.close()
        Image.open(out).convert("RGB").save(out, optimize=True)
        print(out.relative_to(ROOT), Image.open(out).size)

    def close(self):
        self.browser.close()
        self.pw.stop()
        self.srv.shutdown()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--font", required=True, help="a TTF/OTF for the bar labels, as make.py takes it")
    a = ap.parse_args()
    MEDIA.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="pb-readme-"))
    try:
        bright = FILMS / "low-tide-survey.mp4"
        spec = json.loads((FILMS / "low-tide-survey.json").read_text(encoding="utf-8"))
        fmt = lambda s: f"{int(s // 60)}:{s % 60:04.1f}"   # noqa: E731
        (work / "chapters.txt").write_text("".join(f"{fmt(c['start'])} {c['title']}\n" for c in spec["chapters"]),
                                          encoding="utf-8")
        looks = work / "looks"
        subprocess.run([sys.executable, "make.py", "--looks", str(bright), str(work / "chapters.txt"), "--font", a.font,
                        "-o", str(looks)], cwd=ROOT, check=True, capture_output=True)
        project = json.loads((looks / "job" / "project.json").read_text(encoding="utf-8"))
        d = project["duration"]
        scene = lambda kind, v: json.loads((looks / f"scene-{kind}-{v}.json").read_text(encoding="utf-8"))  # noqa: E731

        # the dark example, in kiln with the loaf rider, through the same pipeline
        dark = FILMS / "overnight-proof.mp4"
        dlooks = work / "dark"
        subprocess.run([sys.executable, "make.py", "--looks", str(dark), str(FILMS / "overnight-proof.txt"), "--font", a.font,
                        "--palette", "kiln", "--rider", "loaf", "-o", str(dlooks)], cwd=ROOT, check=True, capture_output=True)
        dproject = json.loads((dlooks / "job" / "project.json").read_text(encoding="utf-8"))
        dscene = json.loads((dlooks / "scene-skin-paper.json").read_text(encoding="utf-8"))

        shot = Shooter()
        try:
            # Hero: the bright film with no options, the dark one in kiln, the list it came from, and
            # the bar at its real 1080p size.
            hero = draw(bright, project, scene("skin", "paper"), a.font, AT, 1920, 1080)
            darkf = draw(dark, dproject, dscene, a.font, 20.4, 1920, 1080)
            lines = (FILMS / "overnight-proof.txt").read_text(encoding="utf-8").splitlines()[:9]
            # a title may carry a short form after "|" for narrow chapters; the picture shows the title
            chap = "".join(f'<div><span style="color:#FFE66A">{l.split(" ", 1)[0]}</span> {l.split(" ", 1)[1].split(" | ")[0]}</div>'
                           for l in lines)
            shot.shoot("readme-hero", f"""{MARK}
<h1>Your YouTube timestamps,<br>drawn into the film.</h1>
<div style="display:grid;grid-template-columns:960px 1fr;gap:40px;margin-top:40px">
 <div><img src="{uri(hero.resize((960, 540), Image.LANCZOS))}" width="960" height="540" alt="">
  <p style="margin-top:12px">A bright film, no options: <code>paper</code> in <code>vellum</code> colours.</p></div>
 <div><img src="{uri(darkf.resize((480, 270), Image.LANCZOS))}" width="480" height="270" alt="">
  <p style="margin-top:12px">A dark film: <code>--palette kiln --rider loaf</code></p>
  <div style="background:#10244A;padding:18px 20px;margin-top:22px;font:500 17px/1.6 'Bard Mono',monospace">
   <div style="opacity:.7;margin-bottom:6px">its chapters.txt</div>{chap}</div></div>
</div>
<p style="margin-top:34px">The bar at its real size in a 1080p frame:</p>
<img src="{uri(around(hero, AT, d, 1440, 80))}" width="1440" height="80" alt="" style="margin-top:10px">""")

            # Six looks, as the website shows them: the same second, a colour per look.
            # from the start of the chapter before the playhead's to the film's end: no word cut at either edge
            starts = [c["start"] for c in project["chapters"]]
            k = max(i for i, s in enumerate(starts) if s <= AT)
            cw = 3840 - round(3840 * starts[k - 1] / d) + 4
            rows = []
            for key, name, line, colour in LOOKS:
                im = around(draw(bright, project, scene("skin", key), a.font, AT), AT, d, cw, 150, None)
                rows.append(f"""<div style="display:grid;grid-template-columns:280px {cw}px;height:150px">
 <div style="background:{colour};color:#10244A;padding:16px 20px">
  <div style="font:800 36px/1 'Barlow Condensed',sans-serif">{name}</div>
  <div class="flag" style="font-size:16px;margin-top:6px">--skin {key}</div>
  <div style="font-size:15px;line-height:1.3;margin-top:6px">{line}</div></div>
 <img src="{uri(im)}" width="{cw}" height="150" alt=""></div>""")
            shot.shoot("readme-skins", f"""<h1 style="font-size:60px">Five pictures of time, and Classic.</h1>
<p class="lead">The same second of the bright example, in every look <code>--looks</code> shows. Drawn at twice 1080p.</p>
<div style="margin-top:30px;display:grid;gap:0">{''.join(rows)}</div>""")

            # Eight palettes, two columns.
            cells = "".join(f"""<div><div style="font-size:19px"><code style="font-size:21px">--palette {n}</code>
 <span style="opacity:.85">&nbsp;{desc}</span></div>
 <img src="{uri(around(draw(bright, project, scene('palette', n), a.font, AT), AT, d, 700, 120))}" width="700" height="120"
  alt="" style="margin-top:8px"></div>""" for n, desc in PALETTES)
            shot.shoot("readme-palettes", f"""<h1 style="font-size:60px">Eight palettes, each with the films it suits.</h1>
<div style="margin-top:30px;display:grid;grid-template-columns:700px 700px;gap:28px 40px">{cells}</div>""")

            # Eight riders under the playhead, drawn at three times 1080p.
            cells = "".join(f"""<div><code style="font-size:20px">--rider {n}</code><div style="font-size:16px;opacity:.85">{desc}</div>
 <img src="{uri(around(draw(bright, project, scene('rider', n), a.font, AT, 5760, 3240), AT, d, 330, 200, 0.5, 70))}"
  width="330" height="200" alt="" style="margin-top:8px"></div>""" for n, desc in RIDERS)
            shot.shoot("readme-riders", f"""<h1 style="font-size:60px">A small figure walks under the playhead.</h1>
<div style="margin-top:30px;display:grid;grid-template-columns:repeat(4,330px);gap:28px 40px">{cells}</div>""")
        finally:
            shot.close()
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
