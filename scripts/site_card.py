#!/usr/bin/env python3
"""Render the site's social card (site/card.png, 1200x630) from a built site: the headline beside
the five rolls as the theatre draws them, paused just before a chapter boundary. Needs Playwright.

    python scripts/site_card.py out/site site/card.png
"""
import base64
import functools
import http.server
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

AT = 20.6   # seconds into Overnight Proof: the playhead just short of "Shaping the loaf" (0:21)


def main(site: Path, out: Path) -> None:
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(site)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}/"
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
        pg.goto(base, wait_until="networkidle")
        pg.wait_for_function("document.querySelector('video').readyState >= 2")
        # a fixed window from the start of "Bulk rise" to the start of "Cold proof overnight": both edges
        # fall on chapter boundaries, so no name is cut at the card's edges
        pg.evaluate(f"(() => {{ window.PB_WINDOW = [14, 25]; const v = document.querySelector('video'); v.pause(); v.currentTime = {AT}; }})()")
        pg.wait_for_timeout(1200)
        pg.add_style_tag(content=".roll.classic, .rolls-hint { display: none !important; }")
        pg.evaluate("window.dispatchEvent(new Event('resize'))")
        pg.wait_for_timeout(600)
        rolls = base64.b64encode(pg.locator("#rolls").screenshot()).decode()
        pg.set_viewport_size({"width": 1200, "height": 630})
        pg.set_content(f"""<html><head><base href="{base}"><link rel="stylesheet" href="style.css"><style>
          body {{ margin: 0; width: 1200px; height: 630px; overflow: hidden; background: var(--ultra); color: var(--ice); }}
          .c {{ display: grid; grid-template-columns: 380px 1fr; gap: 36px; padding: 48px 48px 0 56px; align-items: start; }}
          h1 {{ font-size: 86px; line-height: .92; margin: 22px 0 26px; }}
          p {{ font: 400 22px/1.4 var(--text); margin: 0; }}
          .mark {{ font-size: 26px; }}
          img {{ width: 100%; display: block; }}
        </style></head><body><div class="c"><div>
          <span class="mark"><svg viewBox="0 0 44 18" width="44" height="18"><path d="M0 4h12v10H0z" fill="#FFA791"/><path d="M12 4h9v10h-9z" fill="#68E3AC"/><path d="M21 4h8v10h-8z" fill="#73D9FF"/><path d="M29 4h15v10H29z" fill="#F4F9FF" opacity=".28"/><path d="M28 0h2.4v18H28z" fill="#F23857"/></svg><span>Progress Bard</span></span>
          <h1>Watch the next chapter arrive.</h1>
          <p>Your chapter list, drawn into the film. Five ways, at the same second.</p>
        </div><img src="data:image/png;base64,{rolls}"></div></body></html>""")
        pg.wait_for_timeout(900)
        pg.screenshot(path=str(out))
        b.close()
    srv.shutdown()
    from PIL import Image   # drawn at 2x for sharp type; social cards are 1200 x 630
    Image.open(out).convert("RGB").resize((1200, 630), Image.LANCZOS).save(out, optimize=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
