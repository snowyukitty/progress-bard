#!/usr/bin/env python3
"""Build the Progress Bard website: a chapter theatre where a visitor's own chapter list is drawn
live over an example film, by the same scene language and browser renderer as the gallery.

    python scripts/site_build.py -o out/site [--fonts DIR] [--proof DIR]

The page (site/) is static: HTML, CSS and one script, served with a strict Content-Security-Policy
(scripts and data from the site itself only, nothing sent anywhere). What it reads:

  site/                  the page, its style, its script and pictures
  commission/scene.js    the renderer, copied unchanged
  examples/films/        the three synthetic example films and their chapter projects
  scripts/strip_parts    every scene offered, generated here as title_strip.py makes it

The page's own faces (Barlow Condensed; Bard Sans and Bard Mono, renamed subsets of IBM Plex) are in site/fonts, made by
scripts/site_fonts.py. --fonts names a folder holding atkinson-hyperlegible-next (its .woff2 and
OFL.txt), the face of the bar labels; without it the bar falls back to a system font.
--proof copies a built evidence page (the 0.10 field test) to /proof/.
"""
import argparse
import gzip
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
import title_strip as ts  # noqa: E402
from strip_parts import palettes, riders, skins  # noqa: E402

LOOKS = [
    # id, name, one line, a shorter line for phones, what sets it apart
    ("paper", "Paper", "Cut-paper slips, each laid over the last.", "Paper slips, one over another.",
     "Each chapter is a coloured slip cut by hand; the played part takes the full colour."),
    ("train", "Last Train", "A route map. The train is the playhead.", "The train marks time.",
     "A route map: the train carries the playhead, stations fill in as it passes, its door opens at each one."),
    ("tide", "Undertow", "A tide that breaks where you are.", "It breaks where you are.",
     "A woodcut tide: at the playhead one wave breaks forward over the calm water still ahead."),
    ("press", "Extra!", "One line of type, inked as it plays.", "Type, inked as it plays.",
     "What has played is inked in reverse; a red composing rule marks the moment. Good for talks and documentaries."),
    ("city", "Night Shift", "A street whose windows light up in turn.", "Windows light in turn.",
     "Every chapter is a block of houses; their windows light up, block by block, up to a searchlight."),
    ("classic", "Classic", "Plain blocks.", "Plain blocks.",
     "The quiet one: Title Strip as it was in 0.8, for when the bar should say as little as possible."),
]
FILMS = {
    "overnight-proof": {"title": "Overnight Proof", "about": "A loaf, from starter to morning. 46 seconds, ten chapters.",
                        "rider": "loaf", "palette": "kiln", "look": "paper", "start": 8.0},
    "night-market": {"title": "Night Market", "about": "A night market in forty chapters, three minutes long.",
                     "rider": "lantern", "palette": "transit", "look": "city"},
    "low-tide-survey": {"title": "Low Tide Survey", "about": "A coast at low tide, filmed upright for a phone.",
                        "rider": "boat", "palette": "pastel", "look": "tide"},
}
# The looks section shows each look on the film it suits.
SHOWCASE = {"paper": ("overnight-proof", "kiln", "loaf"), "train": ("night-market", "transit", "none"),
            "tide": ("overnight-proof", "pastel", "boat"), "press": ("overnight-proof", "vellum", "none"),
            "city": ("night-market", "neon", "lantern"), "classic": ("overnight-proof", "original", "crab")}
RIDERS = ["none"] + riders.NAMES
FONTS = ["atkinson-hyperlegible-next"]  # the bar labels; the page faces are in site/fonts
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; "
       "media-src 'self' blob:; font-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; "
       "frame-ancestors 'none'")


def pack(scenes):
    """Scenes share most layers (one look under nine riders): store each distinct layer once."""
    table, index, out = [], {}, {}
    for k, sc in scenes.items():
        refs = []
        for part in [{x: sc[x] for x in sc if x != "layers"}] + sc["layers"]:
            blob = json.dumps(part, separators=(",", ":"), ensure_ascii=False)
            if blob not in index:
                index[blob] = len(table)
                table.append(part)
            refs.append(index[blob])
        out[k] = refs
    return json.dumps({"table": table, "scenes": out}, separators=(",", ":"), ensure_ascii=False).encode()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-o", "--out", type=Path, default=ROOT/"out"/"site")
    ap.add_argument("--fonts", type=Path, help="folder of OFL web fonts")
    ap.add_argument("--proof", type=Path, help="a built evidence page to serve at /proof/")
    a = ap.parse_args()
    out = a.out
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(ROOT/"site", out)
    (out/"data").mkdir()
    (out/"films").mkdir()
    shutil.copy2(ROOT/"commission"/"scene.js", out/"scene.js")

    scenes = {}
    for look, *_ in LOOKS:
        for palette in palettes.FAMILIES:
            spec = palettes.resolve(palette)
            for rider in RIDERS:
                scenes[f"{look}|{palette}|{rider}"] = ts.scene(None, "top", "blocks", "inside", rider,
                                                             skin=look, spec=spec)
    raw = pack(scenes)
    (out/"data"/"scenes.json.gz").write_bytes(gzip.compress(raw, 9, mtime=0))

    films = {}
    for film, about in FILMS.items():
        project = json.loads((ROOT/"examples"/"films"/f"{film}.json").read_text(encoding="utf8"))
        shutil.copy2(ROOT/"examples"/"films"/f"{film}.mp4", out/"films"/f"{film}.mp4")
        portrait = film == "low-tide-survey"
        films[film] = dict(about, project=project, size=[360, 640] if portrait else [640, 360],
                           src=f"films/{film}.mp4", poster=f"films/{film}.jpg")
    data = {
        "looks": [dict(zip(("id", "name", "line", "short", "why"), x)) for x in LOOKS],
        "films": films,
        "showcase": {k: dict(zip(("film", "palette", "rider"), v)) for k, v in SHOWCASE.items()},
        "palettes": [{"id": n, "note": palettes.resolve(n)["note"], "colours": palettes.resolve(n)["colours"]}
                     for n in palettes.FAMILIES],
        "riders": [{"id": r, "suit": "no companion" if r == "none" else riders.SUITS[r]} for r in RIDERS],
    }
    (out/"data"/"site.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")),
                                       encoding="utf8", newline="\n")

    # A poster frame for each film (the first frame that is not black), for the page before video loads.
    import subprocess
    for film in FILMS:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(FILMS[film].get("start", 3)), "-i", str(ROOT/"examples"/"films"/f"{film}.mp4"),
                        "-frames:v", "1", "-q:v", "3", str(out/"films"/f"{film}.jpg")], check=True)

    if a.fonts:
        for name in FONTS:
            src = a.fonts/name
            if (src/f"{name}.woff2").is_file():
                (out/"fonts"/name).mkdir(parents=True, exist_ok=True)
                for f in (f"{name}.woff2", "OFL.txt"):
                    shutil.copy2(src/f, out/"fonts"/name/f)
    if a.proof:
        shutil.copytree(a.proof, out/"proof")

    (out/"_headers").write_text(
        "/*\n"
        f"  Content-Security-Policy: {CSP}\n"
        "  X-Content-Type-Options: nosniff\n"
        "  Referrer-Policy: no-referrer\n"
        "  Permissions-Policy: camera=(), microphone=(), geolocation=()\n"
        "/proof/*\n  ! Content-Security-Policy\n"   # the evidence page brings its own policy (inline styles)
        "/data/*\n  Cache-Control: public, max-age=3600\n"
        "/films/*\n  Cache-Control: public, max-age=86400\n",
        encoding="utf8", newline="\n")
    (out/"robots.txt").write_text("User-agent: *\nAllow: /\nSitemap: https://progress-bard.pages.dev/sitemap.xml\n",
                                 encoding="utf8", newline="\n")
    (out/"sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        '<url><loc>https://progress-bard.pages.dev/</loc></url>\n'
        + ('<url><loc>https://progress-bard.pages.dev/proof/</loc></url>\n' if a.proof else "") + '</urlset>\n',
        encoding="utf8", newline="\n")
    for stray in ("robots.txt", "sitemap.xml"):
        if (out/"proof"/stray).exists():
            (out/"proof"/stray).unlink()
    size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    print(f"{out}  {len(scenes)} scenes ({len(raw)/1e6:.1f} MB raw, "
          f"{(out/'data'/'scenes.json.gz').stat().st_size/1e6:.2f} MB gzip), site {size/1e6:.1f} MB")


if __name__ == "__main__":
    main()
