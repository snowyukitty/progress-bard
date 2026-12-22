#!/usr/bin/env python3
"""Generate the Edge Rail baseline scene: a real chapter progress bar flush with the top or bottom edge.

    python scripts/edge_rail.py [-o commission/baseline/edge-rail.json]

Anatomy (bottom placement; top mirrors it):
  * a full-width rail on the frame edge, one segment per chapter, width proportional to its duration;
    past segments solid, future segments dim, the active segment filling with the accent colour;
  * a playhead at exactly t/d that moves on every frame;
  * a lens: the active chapter magnified into a local track of at least `lens` units, joined to its
    segment on the rail by two thin funnel lines, carrying the chapter number and its short label;
  * an optional dim cue for the next chapter, and an optional edge scrim for bright footage.

Every coordinate is in thousandths of frame width, so `scale` exists to adapt line weights and type
to the frame's display width. The scene is ordinary version 2 JSON; this script only avoids writing
the mirrored formulas by hand.
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Shared vertical frame. up = 1 at the bottom edge (lens above the rail), 0 at the top edge.
FRAME = {
    "up": "place==0",
    "dir": "2*up-1",
    "rh": "6*scale",
    "ry": "up*(H-lift-rh)+(1-up)*lift",
}
# Edge-side rail face (where the rail meets the lens side), lens track and label line.
LENS = {
    "face": "up*ry+(1-up)*(ry+rh)",
    "ly": "face-dir*18*scale-up*3*scale",
    "ty": "face-dir*34*scale",
}


def lets(*parts, **extra):
    out = {}
    for part in parts:
        out.update(part)
    out.update(extra)
    return out


# The active chapter's own segment and its lens window. Inside a per-chapter layer, the active
# chapter is recovered from built-ins: it starts at t-elapsed and (for item k+1) ends at a.
def window(start, end):
    return {
        "sx": f"1000*{start}/d",
        "sw": f"1000*({end}-{start})/d",
        "lw": "max(sw,lens*scale)",
        "lx": "min(max(sx,12),988-lw)",
    }


ACTIVE = window("a", "b")
ENTER = {
    "rise": "ease(clip(elapsed/0.14))",
    "lift2": "(1-rise)*(1-quiet)*dir*4*scale",
}


def scene():
    layers = []
    # 0. Optional scrim: eight nested shades from the edge, darkest at the edge, for bright footage.
    layers.append({
        "draw": "box", "each": 8,
        "let": lets(FRAME, depth="(rh+lift+62*scale)*(i+1)/8", sy="up*(H-depth)"),
        "x": 0, "w": 1000, "y": "sy", "h": "depth",
        "color": "#000000", "opacity": "scrim*0.09",
        "when": "scrim>0",
    })
    # 1. Rail backing: keeps the dim future segments readable on any background.
    layers.append({
        "draw": "box", "let": FRAME,
        "x": 0, "w": 1000, "y": "ry-up*1.5*scale", "h": "rh+1.5*scale",
        "color": "#000000", "opacity": 0.42,
    })
    # 2. Chapter segments: past solid, future dim; gaps fall exactly on chapter starts.
    layers.append({
        "draw": "box", "each": "chapter",
        "let": lets(FRAME, g="(i>0)*1.1*scale"),
        "x": "1000*left+g", "w": "1000*(right-left)-g-(i<count-1)*1.1*scale", "y": "ry", "h": "rh",
        "color": "#FFF7EC", "opacity": "mix(0.26,0.82,right<=p)",
    })
    # 3. Active fill: the accent colour runs from the chapter start to the playhead.
    layers.append({
        "draw": "box",
        "let": lets(FRAME, g="(k>0)*1.1*scale"),
        "x": "1000*left+g", "w": "max(0,1000*(p-left)-g)", "y": "ry", "h": "rh",
        "color": "@ink",
    })
    # 4–5. Playhead: a dark keyline, then a white needle that reaches slightly past the rail.
    for pad, color in ((1.2, "#000000"), (0, "#FFFFFF")):
        layers.append({
            "draw": "box",
            "let": lets(FRAME, ph=f"rh+(5+{pad})*scale", py="up*(ry+rh-ph)+(1-up)*ry"),
            "x": f"1000*p-(1.3+{pad})*scale", "w": f"(2.6+2*{pad})*scale",
            "y": "py", "h": "ph",
            "color": color, "opacity": 0.55 if pad else 1,
        })
    # 6–7. Funnel lines from the active segment's ends to the lens ends.
    for x_rail, x_lens in (("sx", "lx"), ("sx+sw", "lx+lw")):
        layers.append({
            "draw": "line", "let": lets(FRAME, LENS, ACTIVE),
            "points": [[x_rail, "face"], [x_lens, "ly+up*3*scale"]],
            "weight": "0.9*scale", "color": "#FFF7EC", "opacity": 0.42,
        })
    # 8–9. Lens track: the active chapter's own progress, q, at a readable length.
    layers.append({
        "draw": "box", "let": lets(FRAME, LENS, ACTIVE),
        "x": "lx", "w": "lw", "y": "ly", "h": "3*scale",
        "color": "#FFF7EC", "opacity": 0.3,
    })
    layers.append({
        "draw": "box", "let": lets(FRAME, LENS, ACTIVE),
        "x": "lx", "w": "lw*q", "y": "ly", "h": "3*scale",
        "color": "@ink",
    })
    # 10+. Lens label: number in the accent colour, then the mark; each with a soft drop shadow.
    num_w = "1.2*24*scale"
    texts = [
        ("number", "lx", "@ink", "1"),
        ("short", f"lx+{num_w}", "#FFF7EC", "marks==0"),
        ("emoji", f"lx+{num_w}", "#FFF7EC", "marks==1"),
        ("emoji", f"lx+{num_w}", "#FFF7EC", "marks==2"),
        ("short", f"lx+{num_w}+34*scale", "#FFF7EC", "marks==2"),
    ]
    for field, x, color, when in texts:
        # The label may run past the lens to the frame edge whenever the next cue is not beside it.
        room = f"max(40,mix(988-({x}),lw-({x})+lx,cue))" if field != "number" else "60*scale"
        for shadow in (True, False):
            layers.append({
                "draw": "text", "field": field, "align": "left",
                "let": lets(FRAME, LENS, ACTIVE, ENTER, cue="(next==0)*(lx+lw+124*scale<992)*(k<m-1)"),
                "x": f"{x}+{1.4 if shadow else 0}*scale", "y": f"ty+lift2+{1.4 if shadow else 0}*scale",
                "size": "24*scale" if field != "number" else "20*scale",
                "maxWidth": room,
                "color": "#000000" if shadow else color,
                "opacity": f"(0.6+0.4*rise)*{0.55 if shadow else 1}",
                "when": when,
            })
    # Next-chapter cue: dim, after the lens, only when it fits inside the frame.
    nxt = lets(FRAME, LENS, window("(t-elapsed)", "a"), nx="lx+lw+14*scale")
    layers.append({
        "draw": "polygon", "each": "chapter", "let": nxt,
        "points": [["nx", "ty-5*scale"], ["nx+6*scale", "ty"], ["nx", "ty+5*scale"]],
        "color": "#FFF7EC", "opacity": 0.5,
        "when": "(i==k+1)*(next==0)*(nx+110*scale<992)",
    })
    layers.append({
        "draw": "text", "each": "chapter", "field": "short", "align": "left", "let": nxt,
        "x": "nx+12*scale", "y": "ty", "size": "18*scale", "maxWidth": "140*scale",
        "color": "#FFF7EC", "opacity": 0.6,
        "when": "(i==k+1)*(next==0)*(nx+110*scale<992)",
    })
    return {
        "version": 2,
        "name": "Edge Rail",
        "note": "Baseline chapter progress bar: proportional rail on the frame edge, continuous playhead, "
                "active-chapter lens with local progress, next-chapter cue. Authored by the host maintainer, "
                "not by a sealed commission.",
        "edge": "@place",
        "band": 320,
        "controls": {
            "place": {"type": "choice", "label": "Edge", "value": "bottom", "options": ["bottom", "top"],
                      "help": "Which frame edge carries the bar"},
            "marks": {"type": "choice", "label": "Chapter mark", "value": "short",
                      "options": ["short", "emoji", "both"], "help": "What the lens shows after the number"},
            "next": {"type": "choice", "label": "Next cue", "value": "show", "options": ["show", "hide"],
                     "help": "Dim name of the coming chapter beside the lens"},
            "ink": {"type": "color", "label": "Accent", "value": "#F2B451"},
            "scale": {"type": "number", "label": "Size", "value": 1.3, "min": 0.7, "max": 2.4, "step": 0.05,
                      "help": "Line weight and type size; raise it for portrait or small frames"},
            "lens": {"type": "number", "label": "Lens width", "value": 200, "min": 140, "max": 360, "step": 10,
                     "help": "Minimum length of the magnified chapter, in thousandths of width"},
            "lift": {"type": "number", "label": "Edge inset", "value": 0, "min": 0, "max": 160, "step": 2,
                     "help": "Distance from the edge, for players or apps that cover it"},
            "scrim": {"type": "number", "label": "Edge shade", "value": 0.5, "min": 0, "max": 1, "step": 0.05,
                      "help": "Darkening behind the bar for bright footage"},
        },
        "layers": layers,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--out", default=str(ROOT/"commission"/"baseline"/"edge-rail.json"))
    args = ap.parse_args()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(scene(), ensure_ascii=False, indent=1) + "\n", encoding="utf8", newline="\n")
    print(out)


if __name__ == "__main__":
    main()
