#!/usr/bin/env python3
"""Render the site's social card (site/card.png, 1200x630) from a built site: the five looks' bands
   as the "Five ways to tell time" section draws them, under the headline. Needs Playwright (Chromium).

    python scripts/site_card.py out/site site/card.png
"""
import sys, threading, functools, http.server
from pathlib import Path
from playwright.sync_api import sync_playwright
import os, re as _re
class RangeMixin:
    def send_head(self):
        r = self.headers.get("Range")
        path = self.translate_path(self.path)
        if not r or not os.path.isfile(path):
            return super().send_head()
        m = _re.match(r"bytes=(\d*)-(\d*)", r); size = os.path.getsize(path)
        a = int(m.group(1)) if m.group(1) else 0; b = int(m.group(2)) if m.group(2) else size - 1
        f = open(path, "rb"); f.seek(a)
        self.send_response(206); self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Accept-Ranges", "bytes"); self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
        self.send_header("Content-Length", str(b - a + 1)); self.end_headers()
        import io; data = f.read(b - a + 1); f.close(); return io.BytesIO(data)

site, out = Path(sys.argv[1]), Path(sys.argv[2])
class Q(RangeMixin, http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=str(site)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_address[1]}/"
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1600, "height": 1000}, device_scale_factor=1)
    pg.emulate_media(reduced_motion="reduce")
    pg.goto(base, wait_until="networkidle"); pg.wait_for_timeout(1500)
    pg.evaluate("document.getElementById('looks').scrollIntoView()"); pg.wait_for_timeout(1200)
    strips = pg.evaluate("[...document.querySelectorAll('#lookList canvas')].map(c => c.toDataURL())")
    names = pg.evaluate("[...document.querySelectorAll('#lookList h3')].map(h => h.textContent)")
    rows = "".join(f'<div class="r"><b>{n}</b><img src="{s}"></div>' for n, s in zip(names, strips))
    pg.set_viewport_size({"width": 1200, "height": 630})
    pg.set_content(f"""<html><head><base href="{base}"><link rel="stylesheet" href="style.css"><style>
      body{{margin:0;width:1200px;height:630px;background:#161A33;color:#F7EFDF;overflow:hidden;font-family:var(--text)}}
      .c{{padding:44px 56px}} h1{{font-size:64px;margin:0 0 6px}} h1 span{{color:#E0A445}}
      p{{margin:0 0 26px;font-size:24px;color:#E6DCCB}}
      .r{{display:grid;grid-template-columns:170px 1fr;align-items:center;gap:18px;margin:0 0 12px}}
      .r b{{font:750 26px var(--display);text-align:right}} .r img{{width:100%;height:62px;object-fit:cover;object-position:center top;display:block;box-shadow:5px 5px 0 rgba(0,0,0,.35)}}
      .m{{position:absolute;right:56px;top:52px;font:750 24px var(--display);display:flex;gap:10px;align-items:center}}
    </style></head><body><div class="c"><div class="m"><svg width="44" height="18" viewBox="0 0 40 16"><path d="M0 3h11l1 10H0z" fill="#E0A445"/><path d="M12 2h10l-1 11H13z" fill="#2B4C9B"/><path d="M22 3h9v10h-9z" fill="#2E7D7A"/><path d="M30.2 0h1.6v16h-1.6z" fill="#F7EFDF"/></svg>Progress Bard</div>
      <h1>Your chapters, <span>on screen.</span></h1><p>Paste your chapter list, pick a look, see it in the film.</p>{rows}</div></body></html>""")
    pg.wait_for_timeout(900)
    pg.screenshot(path=str(out)); b.close()
srv.shutdown()
