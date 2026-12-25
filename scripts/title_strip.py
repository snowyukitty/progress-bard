#!/usr/bin/env python3
"""Generate Title Strip: a chapter progress bar whose chapter names are written on the bar itself.

    python scripts/title_strip.py [-o commission/baseline/title-strip.json]
        [--style blocks|plate] [--skin classic|tape|sprocket|ink|pixel|tabs|paper]
        [--names inside|none|current] [--rider crab|loaf|tram|lantern|boat|sprout|bot|runner|none|FILE]
        [--palette original|pastel|risograph|neon|vellum|kiln|transit|film | --palette "#E0A458,..."]
        [--place top|bottom] [--tall N]
    python scripts/title_strip.py --film JOB -o take.json     # name mode chosen for this film

The burned-in practice of Bilibili creators and open generators (vmarker, chapter-progress-bar,
chapter-bar-web): the bar is the film's table of contents. Two styles:

  blocks (default, since 0.6): one segment per chapter at its true length, each in
    its chapter's hue, dimmed until played and full once played; names centred in their segments,
    light on the dim part and dark on the played part, the current name changing colour exactly
    where the fill passes under it; a white needle at t/d; a small pixel crab walking under the
    strip at the playhead, in the current chapter's hue, hopping once at each cut.
  plate (0.7): a solid dark name plate over a thin time track where
    colour lives; whole names in three inks; a current-name layout for dense films; optional
    gestures at chosen chapters.

Names, in either style, are only worth writing when a viewer understands them at a glance:
  * each segment shows the chapter's bar label (a plain phrase written for the bar, the chapter's
    "bar" field), else its title, else its short name, else its number; never an emoji;
  * names = none turns the strip into a narrow bar with no text (colour, cuts, needle and the crab):
    the right choice when the names would be numbers, blanks or riddles. scripts/bar_labels.py
    shows what each segment will say and helps write bar labels;
  * --film JOB measures that for the film and picks inside or none (plate: inside or current).

0.9 adds families that compose at generation time (scripts/strip_parts/), one of each per scene:
  skins    classic (the blocks above) and six more characters for the same bar, all square-cornered: tape
           (tape with torn ends and stitches), sprocket (a film strip), ink (a wavering wash and a ruled line),
           pixel (an 8-bit bevelled strip), tabs (index tabs, the current one stepping out),
           paper (0.10: scissor-cut slips laid one over the next, with soft shadows);
  palettes named families with their own ground, needle and label inks (strip_parts/palettes.py);
  riders   the crab and seven more pixel companions (strip_parts/riders.py), or a creator's own
           rider drawn in a small text file (examples/riders/).
The original calls (classic skin, the crab, plain colour lists) give exactly the 0.8.1 output.

--palette film takes the colours from the film's own frames (scripts/film_palette.py).
Coordinates are thousandths of frame width; `scale` adapts the strip to the display width.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
from strip_parts import common, palettes, riders  # noqa: E402
from strip_parts.riders import crab  # noqa: E402,F401  (kept here for older callers)

DEFAULT_PALETTE = ["#E0A458", "#8FA8FF", "#4FD1B5", "#C59BFF", "#66D4F2",
                   "#FFD84D", "#FF7A7A", "#9BE07A", "#F08A62"]
ORDER = ["bar", "title", "short", "number"]


def lets(*parts, **extra):
    out = {}
    for part in parts:
        out.update(part)
    out.update(extra)
    return out


def blocks(palette, place, names, rider, tall, thin, spec=None, rider_layers=None):
    """0.6: hue blocks with names inside (names = inside) or a narrow bar without text (none).

    spec: a named palette (strip_parts.palettes) whose ground, inks and needle replace the 0.8.1 ones;
    rider_layers: a function (frame, top, bottom, when) -> layers for a rider other than the crab.
    """
    c = spec or dict(palettes.BASE, needle="#FFFFFF")
    frame = {"up": "place==1", "bh": "mix(tall,thin,names==1)*scale",
             "by": "up*(H-lift-bh)+(1-up)*lift", "mid": "by+bh/2"}
    seg = lets(frame, g="(i>0)*1.2*scale", sx="1000*left+g", sw="1000*(right-left)-g", cxm="sx+sw/2", px="1000*p")
    layers = [
        # Ground for every segment, then the chapter's own hue dimmed: the hue says which chapter,
        # brightness says played or not (the Colors style of omri-il/chapter-bar-web).
        {"draw": "box", "each": "chapter", "let": seg, "x": "sx", "w": "sw", "y": "by", "h": "bh",
         "color": c["ground"], "opacity": "ground"},
        {"draw": "box", "each": "chapter", "let": seg, "x": "sx", "w": "sw", "y": "by", "h": "bh",
         "color": palette, "opacity": f"mix(dim,dim+{c.get('boost', 0.12)},active)"},
        # Played: whole past segments, and the current one up to the playhead, in the chapter's hue.
        {"draw": "box", "each": "chapter", "let": seg, "x": "sx", "w": "max(0,min(sw,px-sx))",
         "y": "by", "h": "bh", "color": palette, "opacity": "played", "when": "px>sx"},
        # Current segment: a thin bright edge on the frame side, so the eye finds it.
        {"draw": "box", "each": "chapter", "let": seg, "x": "sx", "w": "sw",
         "y": "mix(by,by+bh-min(1.2*scale,bh/4),up)", "h": "min(1.2*scale,bh/4)", "color": palette,
         "opacity": 1, "when": "active"},
    ]
    name = {"draw": "text", "field": "fit", "order": ORDER, "align": "center", "x": "cxm", "y": "mid",
            "size": "text*bh", "maxWidth": "sw-6*scale"}
    # Names on unplayed ground (future, and the current segment beyond the playhead), over a soft
    # dark copy shifted down-right: the ground is light enough to show the film, so on bright
    # footage the shadow is what keeps a light name readable.
    unplayed = {**name, "each": "chapter", "let": seg, "clipLeft": "max(sx,px)", "clipRight": "sx+sw",
                "when": "(names==0)*(px<sx+sw)"}
    layers.append({**unplayed, "x": "cxm+0.6*scale", "y": "mid+0.6*scale", "color": c["halo"],
                   "opacity": c["halo_opacity"]})
    layers.append({**unplayed, "color": c["paper"], "opacity": "mix(0.8,0.98,active)"})
    # Names on played colour (past, and the current segment up to the playhead).
    layers.append({**name, "each": "chapter", "let": seg, "color": c["ink"], "opacity": 0.92,
                   "clipLeft": "sx", "clipRight": "min(sx+sw,px)", "when": "(names==0)*(px>sx)"})
    # Needle.
    layers.append({"draw": "box", "let": frame, "x": "1000*p-0.8*scale", "w": "1.6*scale",
                   "y": "by", "h": "bh", "color": c["needle"], "opacity": 0.95})
    layers += (rider_layers or (lambda *a: crab(palette, *a)))(frame, "by", "by+bh", "(rider==0)")
    controls = {
        "names": {"type": "choice", "label": "Names", "value": names, "options": ["inside", "none"],
                  "help": "Names inside the segments, or a narrow bar without text"},
        "tall": {"type": "number", "label": "Strip height", "value": tall, "min": 10, "max": 50, "step": 1,
                 "help": "With names; thousandths of frame width (16 = 31 px at 1080p)"},
        "thin": {"type": "number", "label": "Narrow height", "value": thin, "min": 3, "max": 16, "step": 0.5,
                 "help": "Without names (7 = 13 px at 1080p; the least that stays 2 px on a phone)"},
        "text": {"type": "number", "label": "Name size", "value": 0.56, "min": 0.3, "max": 0.7, "step": 0.02,
                 "help": "Share of the strip height"},
        "played": {"type": "number", "label": "Played", "value": c["played"], "min": 0.4, "max": 1, "step": 0.02},
        "ground": {"type": "number", "label": "Ground", "value": c["ground_opacity"], "min": 0.1, "max": 0.85,
                   "step": 0.05},
        "dim": {"type": "number", "label": "Unplayed hue", "value": c["dim"], "min": 0, "max": 0.6, "step": 0.02,
                "help": "How much of the chapter's hue shows before it is played"},
    }
    note = ("Chapter progress bar with the names written inside their segments: proportional segments in "
            "per-chapter hues, the current name changing colour under the fill, a pixel crab walking at the "
            "playhead; or, with names = none, a narrow bar without text.")
    return layers, controls, note


def plate(palette, place, names, rider, tall, plate_colour, rest, gesture, at, rider_layers=None):
    """0.7: a solid name plate over a thin time track; names inside, or only the current one."""
    frame = {"up": "place==1", "bh": "tall*scale", "by": "up*(H-lift-bh)+(1-up)*lift", "th": "0.28*bh",
             "ph": "bh-th", "ty": "by+(1-up)*ph", "py": "by+up*th", "fy": "ty+up*th"}
    seg = lets(frame, sx="1000*left", sw="1000*(right-left)", px="1000*p")
    layers = [
        # Plate and resting track: one solid strip, so the names never depend on the footage.
        {"draw": "box", "let": frame, "x": 0, "w": 1000, "y": "py", "h": "ph", "color": "@plate", "opacity": "solid"},
        {"draw": "box", "let": frame, "x": 0, "w": 1000, "y": "ty", "h": "th", "color": "@rest", "opacity": "solid"},
        # Played time, each chapter in its own colour, exactly to t/d.
        {"draw": "box", "each": "chapter", "let": seg, "x": "sx", "w": "max(0,min(sw,px-sx))",
         "y": "ty", "h": "th", "color": palette, "when": "px>sx"},
        # Hairline cuts in the plate colour at every chapter start, never wider than a fifth of the chapter.
        {"draw": "box", "each": "chapter", "let": lets(seg, cw="min(0.045*bh,0.18*sw)"),
         "x": "sx-cw/2", "w": "cw", "y": "ty", "h": "th", "color": "@plate", "when": "i>0"},
    ]
    # The current chapter's range: two small ticks rising from the track into the plate.
    chosen = "+".join(f"(i=={n - 1})" for n in at) or "0"
    special = f"(gesture>0)*({chosen})*(b-a>0.8)"
    for side, extra in (("sx", f"*(1-{special})"), ("sx+sw", "")):
        layers.append({"draw": "box", "each": "chapter", "let": lets(seg, kw="0.045*bh"),
                       "x": f"min(max({side}-kw/2,0),1000-kw)", "w": "kw", "y": "ty-(1-up)*0.075*bh",
                       "h": "th+0.075*bh", "color": palette, "when": f"active{extra}"})
    # Gesture in place of the left tick, stirring once: bump = 16u²(1-u)², peak at 0.21 s, still by 0.42 s.
    stir = {"u0": "clip(elapsed/0.42)", "bump": "(1-quiet)*16*u0*u0*(1-u0)*(1-u0)", "dir": "1-2*up"}
    gw, gh = "0.13*bh", "0.19*bh"
    # Score: a slash leaning about 25 degrees, its foot on the track; the top lifts and leans a little.
    layers.append({"draw": "polygon", "each": "chapter",
                   "let": lets(seg, stir, top=f"fy-dir*({gh}+0.055*bh*bump)", lean=f"0.47*{gh}+0.035*bh*bump"),
                   "points": [["sx", "fy"], [f"sx+{gw}", "fy"], [f"sx+{gw}+lean", "top"], ["sx+lean", "top"]],
                   "color": palette, "when": f"active*{special}*(gesture==1)"})
    # Lamp: a small lantern on a short line, growing at most 12 % and settling.
    layers.append({"draw": "line", "each": "chapter", "let": lets(seg, stir),
                   "points": [["sx", "fy"], ["sx", "fy-dir*0.05*bh"]], "weight": "0.03*bh",
                   "color": palette, "when": f"active*{special}*(gesture==2)"})
    layers.append({"draw": "ellipse", "each": "chapter",
                   "let": lets(seg, stir, lw="0.13*bh*(1+0.12*bump)", lh="0.11*bh*(1+0.12*bump)", lc="fy-dir*0.105*bh"),
                   "x": "sx-lw/2", "y": "lc-lh/2", "w": "lw", "h": "lh",
                   "color": palette, "when": f"active*{special}*(gesture==2)"})
    # Names, whole, in three inks, each centred in its own segment.
    inks = (("active", "@now"), ("(1-active)*(right<=p)", "@past"), ("(1-active)*(left>p)", "@next"))
    name = {"draw": "text", "each": "chapter", "let": lets(seg, ny="py+ph/2"), "field": "fit", "order": ORDER,
            "align": "center", "x": "sx+sw/2", "y": "ny", "size": "0.48*bh", "maxWidth": "sw-0.44*bh"}
    for when, ink in inks:
        layers.append({**name, "color": ink, "when": f"(names==0)*{when}"})
    # Current layout (dense films): one fixed place, number then name, either side of x = 460.
    cur = lets(frame, ny="py+ph/2")
    layers.append({"draw": "text", "let": cur, "field": "number", "align": "right", "x": 460, "y": "ny",
                   "size": "0.40*bh", "maxWidth": "60*scale", "color": "@past", "when": "names==1"})
    layers.append({"draw": "text", "let": cur, "field": "fit", "order": ["bar", "title", "short"], "align": "left",
                   "x": "460+0.35*bh", "y": "ny", "size": "0.50*bh", "maxWidth": "520-0.35*bh", "color": "@now",
                   "when": "names==1"})
    # Needle through the track and a hair into the plate: a soft dark underline, then light.
    for w, color, alpha in (("0.105*bh", "#000000", 0.38), ("0.055*bh", "#FFFAEF", 1)):
        layers.append({"draw": "box", "let": frame, "x": f"min(max(1000*p-{w}/2,0),1000-{w})", "w": w,
                       "y": "ty-(1-up)*0.06*bh", "h": "th+0.06*bh", "color": color, "opacity": alpha})
    layers += (rider_layers or (lambda *a: crab(palette, *a)))(frame, "by", "by+bh", "(rider==0)")
    controls = {
        "names": {"type": "choice", "label": "Names", "value": names, "options": ["inside", "current"],
                  "help": "Every name in its segment, or only the current one (dense films)"},
        "gesture": {"type": "choice", "label": "Gesture", "value": gesture, "options": ["none", "score", "lamp"],
                    "help": "A sign from the film at the few chapters chosen when the scene was made"},
        "tall": {"type": "number", "label": "Strip height", "value": tall, "min": 14, "max": 50, "step": 1,
                 "help": "Thousandths of frame width (25 = 48 px at 1080p)"},
        "solid": {"type": "number", "label": "Plate", "value": 0.94, "min": 0.6, "max": 1, "step": 0.02,
                  "help": "Opacity of the plate and the resting track"},
        "plate": {"type": "color", "label": "Plate colour", "value": plate_colour},
        "rest": {"type": "color", "label": "Unplayed track", "value": rest},
        "now": {"type": "color", "label": "Current name", "value": "#FFF5E3"},
        "past": {"type": "color", "label": "Played name", "value": "#D1C7BA"},
        "next": {"type": "color", "label": "Unplayed name", "value": "#B2A99E"},
    }
    note = ("Chapter progress bar with the names on the bar: a solid name plate with whole names in three inks "
            "over a thin time track where colour, cuts and the needle live.")
    return layers, controls, note


def scene(palette=None, place="top", style="blocks", names="inside", rider="crab", tall=None, thin=7,
          plate_colour="#211D1B", rest="#665E56", gesture="none", at=(), *, skin="classic", spec=None):
    """A Title Strip scene. The positional arguments are the 0.8.1 ones and give its exact output.

    skin: classic (the blocks style) or one of strip_parts.skins.SKINS (blocks style only);
    spec: a resolved palette (strip_parts.palettes.resolve), replacing `palette` and the 0.8.1 ground
    and inks; rider: crab, none, a built-in rider name or a creator's rider file.
    """
    if spec:
        palette = spec["colours"]
    palette = palette or DEFAULT_PALETTE
    legacy_rider = rider in ("crab", "none")
    rider_name = riders.label(rider)
    draw = None if legacy_rider else (lambda frame, top, bottom, when:
                                      riders.build(rider, palette, frame, top, bottom, when))
    extra = []
    if skin != "classic":
        if style != "blocks":
            raise ValueError("skins other than classic take the blocks style")
        from strip_parts import skins
        if skin not in skins.SKINS:
            raise ValueError(f"unknown skin {skin!r}; choose from classic, {', '.join(skins.SKINS)}")
        if names not in ("inside", "none"):
            raise ValueError(f"names {names} is not part of the {skin} skin")
        made = skins.SKINS[skin](spec or palettes.resolve("original", custom=palette), names,
                                 tall or skins.DEFAULT_TALL[skin], thin)
        layers, controls, note = made.layers, made.controls, made.note
        # rider none keeps the crab switchable in the desk (options none, crab), as the classic strip does.
        layers = layers + (riders.build(rider, palette, made.frame, made.top, made.bottom, "(rider==0)")
                           if rider != "none" else riders.crab(list(palette), made.frame, made.top, made.bottom,
                                                                "(rider==1)"))
        title = f"Title Strip · {skin}"
    elif style == "blocks":
        layers, controls, note = blocks(palette, place, names, rider, tall or 16, thin, spec, draw)
        title = "Title Strip"
    else:
        layers, controls, note = plate(palette, place, names, rider, tall or 25, plate_colour, rest, gesture, at,
                                       draw)
        title = "Title Strip · plate"
    if spec or not legacy_rider or skin != "classic":
        extra.append(f"Palette: {spec['name'] if spec else 'custom'}. Rider: {rider_name}.")
    if legacy_rider and skin == "classic":
        rider_control = {"type": "choice", "label": "Rider", "value": rider, "options": ["crab", "none"],
                         "help": "A pixel crab walking at the playhead, hopping once at each cut"}
    else:
        options = [rider_name, "none"] if rider != "none" else ["none", "crab"]
        rider_control = {"type": "choice", "label": "Rider", "value": rider_name, "options": options,
                         "help": f"A companion at the playhead, one gesture at each cut ({riders.SUITS.get(rider, 'your own')})"
                         if rider != "none" else "No companion"}
    return {
        "version": 2,
        "name": title,
        "note": " ".join([note] + extra) + " Authored by the host maintainer, not by a sealed commission.",
        "edge": "@place",
        "band": 60,
        "controls": {
            "place": {"type": "choice", "label": "Edge", "value": place, "options": ["top", "bottom"],
                      "help": "Top keeps clear of subtitles and player controls"},
            "rider": rider_control,
            **controls,
            "scale": {"type": "number", "label": "Size", "value": 1.0, "min": 0.6, "max": 2.4, "step": 0.05},
            "lift": {"type": "number", "label": "Edge inset", "value": 0, "min": 0, "max": 120, "step": 2},
        },
        "layers": layers,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-o", "--out", default=str(ROOT/"commission"/"baseline"/"title-strip.json"))
    ap.add_argument("--style", default="blocks", choices=["blocks", "plate"])
    ap.add_argument("--film", type=Path, help="a job folder: choose the name mode (and film colours) for it")
    ap.add_argument("--names", choices=["inside", "none", "current"])
    ap.add_argument("--palette", help=f'a family ({", ".join(palettes.NAMES)}), or comma-separated #RRGGBB '
                    'one per chapter (cycled)')
    ap.add_argument("--skin", default="classic", help="classic, tape, sprocket, ink, pixel, tabs or paper")
    ap.add_argument("--plate", help="plate style: plate colour")
    ap.add_argument("--rest", help="plate style: colour of the unplayed track")
    ap.add_argument("--place", default="top", choices=["top", "bottom"])
    ap.add_argument("--rider", default="crab",
                    help=f"{', '.join(riders.NAMES)}, none, or a rider file (see examples/riders/)")
    ap.add_argument("--tall", type=float, help="strip height with names (blocks 16, plate 25)")
    ap.add_argument("--thin", type=float, default=7, help="blocks: strip height without names")
    ap.add_argument("--font", help="font to measure names with (as rendered)")
    ap.add_argument("--gesture", default="none", choices=["none", "score", "lamp"])
    ap.add_argument("--at", default="", help="plate style: chapters (1-based) that carry the gesture, e.g. 7,9")
    args = ap.parse_args()
    sys.path.insert(0, str(ROOT/"scripts"))
    palette, plate_colour, rest, names, spec = DEFAULT_PALETTE, "#211D1B", "#665E56", "inside", None
    if args.palette in palettes.FAMILIES:
        spec = palettes.resolve(args.palette)
    elif args.palette == "film" and args.skin != "classic":
        if not args.film:
            ap.error("--palette film needs --film JOB")
        spec = palettes.resolve("film", job=args.film)
    elif args.palette == "film" or (args.film and args.style == "plate" and not args.palette):
        if not args.film:
            ap.error("--palette film needs --film JOB")
        import film_palette
        palette, _ = film_palette.palette(args.film)
        plate_colour, rest = film_palette.tones(args.film)
    elif args.palette:
        palette = args.palette.split(",")
    if args.film:
        import bar_labels
        rows = bar_labels.audit(args.film, args.style, args.tall, font=args.font)
        names, blind = bar_labels.recommend(rows)
        if args.style == "plate" and names == "none":
            names = "current"
        print(f"film: {blind} of {len(rows)} chapters would show no word -> names {names}", file=sys.stderr)
    names = args.names or names
    if (args.style, names) in (("blocks", "current"), ("plate", "none")):
        ap.error(f"--names {names} is not part of the {args.style} style")
    at = [int(n) for n in args.at.split(",") if n.strip()]
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        doc = scene(palette, args.place, args.style, names, args.rider, args.tall, args.thin,
                    args.plate or plate_colour, args.rest or rest, args.gesture, at, skin=args.skin, spec=spec)
    except ValueError as e:
        ap.error(str(e))
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf8", newline="\n")
    print(out)


if __name__ == "__main__":
    main()
