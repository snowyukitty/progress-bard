#!/usr/bin/env python3
"""The Title Strip gallery: one player, the bar in front, every skin, palette and rider a click away.

    python scripts/strip_gallery.py --font FONT [--face 0] [-o out/gallery] [--contract [all]] [--jobs 8]

One offline HTML page for people choosing a bar. A single large player shows one film with the
chosen strip; below it the bar around the playhead is enlarged. Pickers switch film, skin, colours,
rider and the narrow strip. "Compare" stacks complete bars (only the strip and the footage behind
it) for every skin, every palette or every rider, all at the player's time, so they are compared
as bars rather than as many small films. "Picks" are pairings chosen together; a click loads one.

Every combination is generated here by the same code as scripts/title_strip.py and drawn in the
browser by commission/scene.js, the desk's renderer.

--contract runs the progress contract (commission/contract.py, P1-P5) at the film's own size on
the picks, every skin x palette with each film's own rider, and every rider on the classic strip;
--contract all checks every combination (slow). Results are cached in the output folder by scene,
project, size and font. The player says "not measured" for a combination that was not checked,
never "pass".

Only the synthetic films made by scripts/fixture_films.py are used (trials/<film>/job): no other
media, notes or records are read, and the page names no local path. Fonts are not bundled: the page
asks the browser for the font family you pass (installed on this machine).
"""
import argparse
import base64
import copy
import functools
import gzip
import hashlib
import html
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"scripts"), str(ROOT/"commission")]
from PIL import Image, ImageFont  # noqa: E402

import title_strip as ts  # noqa: E402
from strip_parts import palettes, riders  # noqa: E402

FILMS = {
    "overnight-proof": {"title": "Overnight Proof", "rider": "loaf", "about": "a loaf, from starter to morning"},
    "low-tide-survey": {"title": "Low Tide Survey", "rider": "boat", "about": "a coast at low tide, upright"},
    "night-market": {"title": "Night Market", "rider": "lantern", "about": "forty chapters of a night market"},
}
SKINS = ["paper", "train", "tide", "press", "city", "classic", "tape", "sprocket", "ink", "pixel", "tabs"]
SKIN_NOTES = {
    "classic": "Title Strip 0.8.1: flat chapter blocks, names inside.",
    "tape": "Washi tape strips with stitched seams and a sewing-pin playhead.",
    "sprocket": "Film stock: tinted cells, one perforation rail, dark splices.",
    "ink": "Watercolour wash with a hand-ruled edge and an ink nib.",
    "pixel": "An 8-bit strip: stepped corners and bevelled played cells.",
    "tabs": "Index tabs; the current chapter's tab steps out toward the picture.",
    "paper": "Cut paper: scissor-cut slips laid one over the next, each with a soft shadow.",
    "train": "Last Train: a route map, chapters as stations, a train carrying the playhead.",
    "tide": "Undertow: played time is water come in; a woodcut wave breaks at the playhead.",
    "press": "Extra!: one line of newspaper type, inked in reverse as it plays, a red composing rule.",
    "city": "Night Shift: a pixel street at night whose windows light up block by block.",
}
PICKS = [
    # film, skin, palette, rider, names ("auto" = what the film's labels allow, or "none"), why
    ("overnight-proof", "paper", "kiln", "loaf", "auto", "Cut paper in kiln colours, and a loaf that springs at every cut."),
    ("night-market", "train", "transit", "tram", "auto", "Forty stations on one line, and a tram that stops at each."),
    ("overnight-proof", "tide", "pastel", "boat", "auto", "A woodcut tide coming in over a night of baking."),
    ("overnight-proof", "press", "vellum", "none", "auto", "The recipe set as one line of type, inked as it plays."),
    ("night-market", "city", "neon", "lantern", "auto", "The market street lights up, window by window."),
    ("low-tide-survey", "tide", "original", "boat", "auto", "Upright, for a phone: the tide on a coastal survey."),
    ("night-market", "paper", "transit", "tram", "none", "Forty paper slips like confetti, a tram riding the cuts."),
    ("overnight-proof", "tape", "kiln", "loaf", "auto", "Warm washi tape and a loaf that springs at every cut."),
    ("low-tide-survey", "pixel", "pastel", "crab", "auto", "The crab walks on a strip drawn in its own pixels."),
    ("night-market", "sprocket", "neon", "lantern", "none", "Forty chapters on lit film stock, a lantern swinging."),
    ("overnight-proof", "ink", "vellum", "sprout", "auto", "Frosted paper and sumi ink: a light bar for bright footage."),
    ("night-market", "tabs", "transit", "tram", "none", "Metro colours for a dense film; the current tab steps out."),
    ("overnight-proof", "tabs", "risograph", "runner", "auto", "Index tabs and a runner who leaps each cut."),
    ("low-tide-survey", "ink", "pastel", "boat", "auto", "A watercolour coast and a paper boat cresting."),
    ("low-tide-survey", "classic", "film", "cat", "auto", "Colours from the film itself, and a rider drawn in a text file."),
    ("overnight-proof", "classic", "original", "crab", "auto", "Title Strip 0.8.1, for reference."),
]
CAT = "examples/riders/cat.txt"
RIDERS = ["none"] + riders.NAMES + ["cat"]


def job(film):
    return ROOT/"trials"/film/"job"


def load(film):
    folder = job(film)
    manifest = json.loads((folder/"manifest.json").read_text(encoding="utf8"))
    project = json.loads((folder/"project.json").read_text(encoding="utf8"))
    return manifest, project


def names_for(film, font, face=0):
    import bar_labels
    rows = bar_labels.audit(job(film), "blocks", None, font=font)   # audit measures with face 0
    return bar_labels.recommend(rows)[0]


@functools.lru_cache(None)
def spec_for(palette, film):
    return palettes.resolve(palette, job=job(film) if palette == "film" else None)


def make_scene(film, skin, palette, rider, names):
    spec = spec_for(palette, film)
    if rider == "cat":
        rider = str(ROOT/CAT)
    return ts.scene(None, "top", "blocks", names, rider, skin=skin, spec=copy.deepcopy(spec))


def frames(film, width=640):
    manifest, _ = load(film)
    out = []
    for j, row in enumerate(manifest["samples"]):
        with Image.open(job(film)/"frames"/f"{j:03d}.png") as im:
            im = im.convert("RGB")
            im = im.resize((width, round(im.height*width/im.width)), Image.BILINEAR)
            buf = BytesIO()
            im.save(buf, "JPEG", quality=80)
        out.append({"t": row["seek"], "src": "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()})
    return out


def key(scene, project, size, font_digest):
    blob = json.dumps([scene, project, size, font_digest], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode()).hexdigest()[:20]


def run_contract(args):
    film, scene, font, face = args
    from contract import check
    from score import Score
    manifest, project = load(film)
    src = manifest["source"]
    report = check(Score(project, scene, font, face), src["width"], src["height"], src["fps"])
    return {k: report[k]["passed"] for k in ("P1_track", "P2_position", "P3_chapters", "P4_cut", "P5_phone")} | \
        {"passed": report["passed"], "size": f"{src['width']}x{src['height']}"}


def combos(auto_names):
    """Every combination the page offers, as (film, skin, palette, rider, names) with names resolved."""
    for film in FILMS:
        for names in ("auto", "none"):
            for skin in SKINS:
                for palette in palettes.NAMES:
                    for rider in RIDERS:
                        yield film, skin, palette, rider, names


def checked_by_default(c):
    film, skin, palette, rider, names = c
    pick = any(c == p[:5] for p in PICKS)
    matrix = names == "auto" and rider == FILMS[film]["rider"]
    rider_row = names == "auto" and skin == "classic" and palette == "original"
    return pick or matrix or rider_row


def pack(scenes):
    """Scenes share most layers (one skin body under ten riders): store each distinct layer once."""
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
    raw = json.dumps({"table": table, "scenes": out}, separators=(",", ":"), ensure_ascii=False).encode()
    return base64.b64encode(gzip.compress(raw, 9, mtime=0)).decode(), len(raw)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--font", required=True, help="a font file to measure names with; the page asks for its family")
    ap.add_argument("--face", type=int, default=0)
    ap.add_argument("-o", "--out", type=Path, default=ROOT/"out"/"gallery")
    ap.add_argument("--contract", nargs="?", const="default", choices=["default", "all"],
                    help="run the progress contract on the default set, or on every combination")
    ap.add_argument("--jobs", type=int, default=8)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    family = ImageFont.truetype(a.font, 20, index=a.face).getname()[0]
    font_digest = hashlib.sha256(Path(a.font).read_bytes()).hexdigest()[:16]
    auto = {film: names_for(film, a.font, a.face) for film in FILMS}
    projects, sizes = {}, {}
    for film in FILMS:
        manifest, projects[film] = load(film)
        sizes[film] = [manifest["source"]["width"], manifest["source"]["height"]]
    scenes, keys = {}, {}
    for c in combos(auto):
        film, skin, palette, rider, names = c
        sc = make_scene(film, skin, palette, rider, auto[film] if names == "auto" else names)
        name = "|".join(c)
        scenes[name] = sc
        keys[name] = key(sc, projects[film], sizes[film], [font_digest, a.face])
    cache_file = a.out/"contract-cache.json"
    cache = json.loads(cache_file.read_text(encoding="utf8")) if cache_file.is_file() else {}
    if a.contract:
        wanted = [n for n in scenes if a.contract == "all" or checked_by_default(tuple(n.split("|")))]
        todo = {}
        for n in wanted:
            if keys[n] not in cache:
                todo.setdefault(keys[n], n)
        print(f"contract: {len(todo)} to check, {len(wanted) - len(todo)} cached or shared", file=sys.stderr)
        with ProcessPoolExecutor(a.jobs) as pool:
            jobs = {k: pool.submit(run_contract, (n.split("|")[0], scenes[n], a.font, a.face)) for k, n in todo.items()}
            for i, (k, fut) in enumerate(jobs.items(), 1):
                try:
                    cache[k] = fut.result()
                except Exception as e:  # a scene that does not render is a failed check, not a crash
                    cache[k] = {"passed": False, "error": str(e)[:200]}
                print(f"  {i}/{len(jobs)} {todo[k]}: {'pass' if cache[k]['passed'] else 'FAIL'}", file=sys.stderr)
                cache_file.write_text(json.dumps(cache, indent=1), encoding="utf8", newline="\n")
    contract = {n: cache[keys[n]] for n in scenes if keys[n] in cache}
    blob, raw_size = pack(scenes)
    palette_rows = []
    for n in palettes.NAMES:
        if n == "film":
            palette_rows.append({"id": n, "note": "Each chapter's colour measured from its own frames.",
                                 "colours": {f: palettes.resolve(n, job=job(f))["colours"] for f in FILMS}})
        else:
            r = palettes.resolve(n)
            palette_rows.append({"id": n, "note": r["note"], "colours": r["colours"], "ground": r["ground"]})
    data = {
        "family": family,
        "films": {film: dict(about, project=projects[film], frames=frames(film), size=sizes[film], auto=auto[film])
                  for film, about in FILMS.items()},
        "skins": [{"id": k, "note": SKIN_NOTES[k]} for k in SKINS],
        "palettes": palette_rows,
        "riders": [{"id": r, "note": "no rider" if r == "none" else
                    riders.SUITS.get(r, "a creator's own rider, drawn in a text file")} for r in RIDERS],
        "picks": [dict(zip(("film", "skin", "palette", "rider", "names", "why"), p)) for p in PICKS],
        "contract": contract,
        "total": len(scenes),
    }
    engine = (ROOT/"commission"/"scene.js").read_text(encoding="utf8")
    page = (PAGE.replace("/*@SCENE_JS@*/", engine)
            .replace("/*@DATA@*/null", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
            .replace("@SCENES@", blob))
    (a.out/"index.html").write_text(page, encoding="utf8", newline="\n")
    failed = [n for n, r in contract.items() if not r["passed"]]
    print(a.out/"index.html")
    print(f"{len(scenes)} combinations ({raw_size/1e6:.1f} MB of scenes, {len(blob)/1e6:.1f} MB packed); "
          f"contract measured {len(contract)}, failed {len(failed)}")
    for n in failed:
        print(f"  FAIL {n}: {contract[n]}")


PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Progress Bard · Title Strip</title>
<style>
  :root { color-scheme: dark; --bg: #141518; --panel: #1C1D21; --line: #2B2C32; --ink: #EDEAE3; --mute: #9C998F;
          --ok: #86D69A; --bad: #FF8A80; }
  * { box-sizing: border-box; }
  body { margin: 0; background: var(--bg); color: var(--ink); font: 15px/1.5 system-ui, sans-serif; }
  .wrap { max-width: 1160px; margin: 0 auto; padding: 0 24px; }
  header { padding: 34px 0 18px; }
  h1 { font-size: 26px; margin: 0 0 6px; font-weight: 650; letter-spacing: -0.01em; }
  h2 { font-size: 18px; margin: 44px 0 4px; font-weight: 650; }
  .lede, .sub { color: var(--mute); margin: 0; max-width: 760px; }
  .sub { margin-bottom: 14px; }
  .stage { background: #000; overflow: hidden; display: flex; justify-content: center; }
  .stage canvas { display: block; max-width: 100%; }
  .loupe-cap { color: var(--mute); font-size: 12px; margin: 12px 0 4px; }
  canvas.band { display: block; width: 100%; background: #000; }
  .transport { display: flex; align-items: center; gap: 12px; margin: 14px 0 6px; }
  .transport button { width: 38px; height: 34px; border: 1px solid var(--line);
                      background: var(--panel); color: var(--ink); font-size: 15px; cursor: pointer; }
  .transport input[type=range] { flex: 1; -webkit-appearance: none; appearance: none; height: 22px; background: transparent; }
  .transport input[type=range]::-webkit-slider-runnable-track { height: 4px; background: var(--mute); }
  .transport input[type=range]::-moz-range-track { height: 4px; background: var(--mute); }
  .transport input[type=range]::-webkit-slider-thumb { -webkit-appearance: none; width: 10px; height: 20px; margin-top: -8px; background: var(--ink); border: 0; border-radius: 0; }
  .transport input[type=range]::-moz-range-thumb { width: 10px; height: 20px; background: var(--ink); border: 0; border-radius: 0; }
  .transport input[type=range]:focus-visible { outline: 2px solid var(--ink); outline-offset: 2px; }
  .transport .time { font-variant-numeric: tabular-nums; color: var(--mute); font-size: 13px; min-width: 96px; text-align: right; }
  .transport select { background: var(--panel); color: var(--ink); border: 1px solid var(--line); padding: 5px; }
  .now { color: var(--mute); font-size: 13px; min-height: 20px; }
  .pickers { display: grid; grid-template-columns: 92px 1fr; gap: 10px 14px; margin-top: 18px; align-items: start; }
  .pickers .k { color: var(--mute); font-size: 13px; padding-top: 6px; }
  .opts { display: flex; flex-wrap: wrap; gap: 6px; }
  .opts button { background: var(--panel); color: var(--ink); border: 1px solid var(--line);
                 padding: 5px 11px; font: inherit; font-size: 13px; cursor: pointer; display: inline-flex; gap: 7px; align-items: center; }
  .opts button:hover { border-color: #55565e; }
  .opts button[aria-pressed=true] { background: var(--ink); color: #141518; border-color: var(--ink); }
  .sw { display: inline-flex; } .sw i { width: 7px; height: 12px; display: inline-block; }
  .about { margin-top: 16px; padding: 12px 14px; background: var(--panel); font-size: 13px; color: var(--mute); }
  .about b { color: var(--ink); font-weight: 600; }
  .badge { display: inline-block; margin-top: 6px; font-size: 12px; }
  .pass { color: var(--ok); } .fail { color: var(--bad); }
  .tabs { display: flex; gap: 6px; margin: 4px 0 14px; }
  .rows { display: grid; gap: 14px; }
  .row { cursor: pointer; }
  .row .lab { display: flex; justify-content: space-between; font-size: 13px; margin-bottom: 4px; }
  .row .lab span:last-child { color: var(--mute); }
  .row.current .lab span:first-child::before { content: "● "; }
  .picks { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 520px), 1fr)); gap: 16px; }
  .pick { background: var(--panel); border: 1px solid var(--line); padding: 10px; cursor: pointer; text-align: left; color: inherit; font: inherit; }
  .pick:hover { border-color: #55565e; }
  .pick .t { font-weight: 600; font-size: 13px; margin-top: 8px; }
  .pick .w { color: var(--mute); font-size: 13px; }
  footer { color: var(--mute); padding: 40px 0 60px; font-size: 13px; max-width: 820px; }
</style>
</head>
<body>
<div class="wrap">
<header>
  <h1>Title Strip</h1>
  <p class="lede">A chapter progress bar burned into a film: the whole film, every chapter at its true length,
  the current position. Choose its skin, colours and a small rider; the bar stays a progress bar.</p>
</header>

<div class="stage"><canvas id="stage"></canvas></div>
<div class="transport">
  <button id="play" title="Play / pause (space)">❚❚</button>
  <input id="scrub" type="range" min="0" max="1000" value="0" step="1" aria-label="Time">
  <span class="time" id="time">0:00 / 0:00</span>
  <select id="speed" aria-label="Speed"><option value="1">1×</option><option value="2" selected>2×</option><option value="4">4×</option></select>
</div>
<div class="now" id="now"></div>
<div class="loupe-cap">The bar around the playhead, enlarged</div>
<canvas class="band" id="loupe"></canvas>

<div class="pickers" id="pickers"></div>
<div class="about" id="about"></div>

<h2>Compare</h2>
<p class="sub">Complete bars stacked at the player's time: only the strip and the footage behind it. Click one to choose it.</p>
<div class="tabs opts" id="cmp-tabs"></div>
<div class="rows" id="rows"></div>

<h2>Picks</h2>
<p class="sub">Skin, colours and rider chosen together for a film. Click to load into the player.</p>
<div class="picks" id="picks"></div>

<footer id="foot"></footer>
</div>
<script>/*@SCENE_JS@*/</script>
<script>
const D = /*@DATA@*/null;
const PACKED = "@SCENES@";
const CROP = 38;
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
const S = { film: "overnight-proof", skin: "tide", palette: "kiln", rider: "loaf", names: "auto",
            t: 0, playing: true, cmp: "skin" };
const images = {};
for (const [id, f] of Object.entries(D.films)) images[id] = f.frames.map((fr) => { const im = new Image(); im.src = fr.src; return im; });
let PACK = null;
const compiled = new Map();

async function unpack() {
  const bin = Uint8Array.from(atob(PACKED), (c) => c.charCodeAt(0));
  const text = await new Response(new Blob([bin]).stream().pipeThrough(new DecompressionStream("gzip"))).text();
  PACK = JSON.parse(text);
}
const name = (o) => [o.film, o.skin, o.palette, o.rider, o.names].join("|");
function scene(o) {
  const n = name(o);
  if (!compiled.has(n)) {
    const refs = PACK.scenes[n];
    const sc = Object.assign({}, PACK.table[refs[0]], { layers: refs.slice(1).map((r) => PACK.table[r]) });
    compiled.set(n, BardScene.compile(D.films[o.film].project, sc, { family: JSON.stringify(D.family) }));
  }
  return compiled.get(n);
}
function frameAt(film, t) {
  const fr = D.films[film].frames; let j = 0;
  for (let i = 0; i < fr.length; i++) if (fr[i].t <= t) j = i;
  return images[film][j];
}
// Draw the film frame and the strip at full size into ctx (w x h).
function full(ctx, o, t, w, h) {
  const im = frameAt(o.film, t);
  if (im.complete) ctx.drawImage(im, 0, 0, w, h); else ctx.clearRect(0, 0, w, h);
  BardScene.render(scene(o), ctx, t, w, h);
}
// Draw only the strip's band (the footage behind it and the bar) of a frame w wide into a band canvas.
function band(cv, o, t, w) {
  const f = D.films[o.film], h = Math.round(w * f.size[1] / f.size[0]);
  const bh = Math.round(w * CROP / 1000);  // the bar and its rider reach 34/1000 at most
  if (cv.width !== w || cv.height !== bh) { cv.width = w; cv.height = bh; }
  const ctx = cv.getContext("2d"), im = frameAt(o.film, t);
  if (im.complete) ctx.drawImage(im, 0, 0, im.naturalWidth, im.naturalHeight * bh / h, 0, 0, w, bh);
  BardScene.render(scene(o), ctx, t, w, h);
}
const dpr = Math.min(window.devicePixelRatio || 1, 2);

// ---- player
const stage = $("stage"), loupe = $("loupe"), big = document.createElement("canvas");
function sizeStage() {
  const f = D.films[S.film], W = stage.parentElement.clientWidth;
  const portrait = f.size[1] > f.size[0];
  const cssW = portrait ? Math.min(W, 380) : W;
  stage.style.width = cssW + "px";
  stage.width = Math.round(cssW * dpr);
  stage.height = Math.round(stage.width * f.size[1] / f.size[0]);
}
function drawPlayer() {
  const f = D.films[S.film], d = f.project.duration;
  full(stage.getContext("2d"), S, S.t, stage.width, stage.height);
  // Loupe: render the band at 2.5x the stage width and show the window around the playhead.
  const lw = Math.round(loupe.clientWidth * dpr), zoom = f.size[1] > f.size[0] ? 1 : 2.5;
  const BW = Math.round(lw * zoom);
  band(big, S, S.t, BW);
  if (loupe.width !== lw || loupe.height !== big.height) { loupe.width = lw; loupe.height = big.height; }
  const sx = Math.min(Math.max(BW * S.t / d - lw * 0.5, 0), BW - lw);
  loupe.getContext("2d").drawImage(big, sx, 0, lw, big.height, 0, 0, lw, big.height);
  $("scrub").value = Math.round(1000 * S.t / d);
  $("time").textContent = `${clock(S.t)} / ${clock(d)}`;
  const ch = f.project.chapters; let k = 0;
  for (let i = 0; i < ch.length; i++) if (ch[i].start <= S.t) k = i;
  $("now").textContent = `Chapter ${k + 1} of ${ch.length}: ${ch[k].bar || ch[k].title}`;
}

// ---- pickers
const PICKERS = [
  ["film", "Film", Object.entries(D.films).map(([id, f]) => ({ id, label: f.title }))],
  ["skin", "Skin", D.skins.map((s) => ({ id: s.id, label: s.id }))],
  ["palette", "Colours", D.palettes.map((p) => ({ id: p.id, label: p.id }))],
  ["rider", "Rider", D.riders.map((r) => ({ id: r.id, label: r.id }))],
  ["names", "Names", [{ id: "auto", label: "inside the bar" }, { id: "none", label: "narrow strip, no text" }]],
];
function swatch(pid) {
  const p = D.palettes.find((x) => x.id === pid);
  const cs = Array.isArray(p.colours) ? p.colours : p.colours[S.film];
  return `<span class="sw">${cs.slice(0, 8).map((c) => `<i style="background:${c}"></i>`).join("")}</span>`;
}
function buildPickers() {
  const box = $("pickers"); box.innerHTML = "";
  for (const [key, label, opts] of PICKERS) {
    box.insertAdjacentHTML("beforeend", `<div class="k">${label}</div>`);
    const row = document.createElement("div"); row.className = "opts";
    for (const o of opts) {
      const b = document.createElement("button");
      b.innerHTML = (key === "palette" ? swatch(o.id) : "") + esc(o.label);
      b.setAttribute("aria-pressed", S[key] === o.id);
      b.onclick = () => choose({ [key]: o.id });
      row.appendChild(b);
    }
    box.appendChild(row);
  }
}
function about() {
  const sk = D.skins.find((s) => s.id === S.skin), p = D.palettes.find((x) => x.id === S.palette);
  const r = D.riders.find((x) => x.id === S.rider), c = D.contract[name(S)];
  const f = D.films[S.film];
  const badge = !c ? `<span class="badge">Progress contract: not measured for this combination.</span>`
    : c.passed ? `<span class="badge pass">Progress contract P1–P5: pass, measured on rendered frames at ${c.size}.</span>`
    : `<span class="badge fail">Progress contract: fail ${esc(JSON.stringify(c))}</span>`;
  $("about").innerHTML = `<b>${esc(S.skin)}</b> — ${esc(sk.note)}<br><b>${esc(S.palette)}</b> — ${esc(p.note)}<br>` +
    `<b>${esc(S.rider)}</b> — ${esc(r.note)}` +
    (S.names === "auto" && f.auto === "none" ? "<br>This film's names do not fit inside the bar, so it is the narrow strip either way." : "") +
    `<br>${badge}`;
}
function choose(change, scroll) {
  Object.assign(S, change);
  sizeStage(); buildPickers(); about(); buildRows(); drawPlayer();
  if (scroll) $("stage").scrollIntoView({ behavior: "smooth", block: "start" });
}

// ---- compare
const CMP = [["skin", "Skins"], ["palette", "Colours"], ["rider", "Riders"]];
let rows = [];
function buildRows() {
  const tabs = $("cmp-tabs"); tabs.innerHTML = "";
  for (const [k, label] of CMP) {
    const b = document.createElement("button"); b.textContent = label;
    b.setAttribute("aria-pressed", S.cmp === k);
    b.onclick = () => { S.cmp = k; buildRows(); };
    tabs.appendChild(b);
  }
  const box = $("rows"); box.innerHTML = ""; rows = [];
  const list = { skin: D.skins, palette: D.palettes, rider: D.riders }[S.cmp];
  for (const item of list) {
    const o = Object.assign({}, S, { [S.cmp]: item.id });
    const div = document.createElement("div");
    div.className = "row" + (S[S.cmp] === item.id ? " current" : "");
    div.innerHTML = `<div class="lab"><span>${esc(item.id)}</span><span>${esc(item.note)}</span></div>`;
    const cv = document.createElement("canvas"); cv.className = "band";
    div.appendChild(cv); div.onclick = () => choose({ [S.cmp]: item.id }, true);
    box.appendChild(div);
    rows.push({ cv, o, visible: true });
  }
  rows.forEach((r) => io.observe(r.cv));
}
const io = new IntersectionObserver((es) => es.forEach((e) => { const r = rows.find((x) => x.cv === e.target); if (r) r.visible = e.isIntersecting; }));
function drawRows() {
  for (const r of rows) if (r.visible) band(r.cv, r.o, S.t, Math.round(r.cv.clientWidth * dpr));
}

// ---- picks (static: drawn once, at 40% of the film)
function buildPicks() {
  const box = $("picks");
  for (const p of D.picks) {
    const b = document.createElement("button"); b.className = "pick";
    const cv = document.createElement("canvas"); cv.className = "band";
    b.appendChild(cv);
    b.insertAdjacentHTML("beforeend", `<div class="t">${esc(D.films[p.film].title)} · ${esc(p.skin)} · ${esc(p.palette)} · ${esc(p.rider)}${p.names === "none" ? " · narrow" : ""}</div><div class="w">${esc(p.why)}</div>`);
    b.onclick = () => choose({ film: p.film, skin: p.skin, palette: p.palette, rider: p.rider, names: p.names }, true);
    box.appendChild(b);
    const paint = () => band(cv, p, 0.4 * D.films[p.film].project.duration, Math.round(cv.clientWidth * dpr));
    const im = frameAt(p.film, 0.4 * D.films[p.film].project.duration);
    im.complete ? paint() : im.addEventListener("load", paint, { once: true });
  }
}

// ---- clock
let last = null;
function tick(now) {
  if (last !== null && S.playing) {
    const d = D.films[S.film].project.duration;
    S.t = (S.t + (now - last) / 1000 * +$("speed").value) % d;
  }
  last = now;
  drawPlayer(); drawRows();
  requestAnimationFrame(tick);
}
$("play").onclick = () => { S.playing = !S.playing; $("play").textContent = S.playing ? "❚❚" : "▶"; };
$("scrub").oninput = (e) => { S.t = e.target.value / 1000 * D.films[S.film].project.duration * 0.9999; };
document.addEventListener("keydown", (e) => { if (e.code === "Space" && e.target === document.body) { e.preventDefault(); $("play").click(); } });
window.addEventListener("resize", () => sizeStage());

const measured = Object.values(D.contract), bad = measured.filter((c) => !c.passed).length;
$("foot").innerHTML = `The films are synthetic, made by <code>scripts/fixture_films.py</code>. ${D.total} combinations are offered here; ` +
  `the progress contract (P1 whole-film track, P2 position, P3 true chapter boundaries, P4 change on the cut, P5 2 px on a 390 px phone) ` +
  `was measured on ${measured.length} of them${measured.length ? `, ${bad ? bad + " failed" : "all pass"}` : ""}. ` +
  `"Not measured" never means pass. Legibility over footage is judged by eye.`;

unpack().then(() => { choose({}); buildPicks(); requestAnimationFrame(tick); })
  .catch((e) => { document.body.insertAdjacentHTML("afterbegin", `<p class="fail">Cannot unpack scenes: ${esc(e.message)}</p>`); });
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
