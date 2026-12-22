#!/usr/bin/env python3
"""Generate Phase Ribbon: a quiet, decorative chapter progress bar that keeps away from subtitles.

    python scripts/phase_ribbon.py [-o commission/baseline/phase-ribbon.json]
                                   [--palette "#E0A458,#8FA8FF,..."] [--rider crab|dot|none] [--place top|bottom]

Where Edge Rail is a readable instrument, Phase Ribbon is an accompaniment:
  * a thin full-width ribbon on one frame edge (top by default, because subtitles and lower thirds
    live at the bottom), one segment per chapter, width proportional to its duration;
  * every chapter has its own hue, so the stages of the film read as colour before any word is read:
    past chapters keep their colour, future chapters show it as a faint tint, the active one fills;
  * a small rider walks with the playhead (a pixel crab, a dot, or nothing) and hops once at each cut;
  * text at three volumes: the coming chapter's name whispers where the rider will arrive (optional),
    the name is said at reading size on the cut, then either leaves or shrinks into a small tag the
    rider carries. With "leave", nothing but the ribbon and the rider stays on screen.

Ideas borrowed from open-source players: per-chapter state styling
(Vidstack's active/ended chapter attributes), gaps at chapter starts (YouTube), and keeping the
chapter list exportable as container chapters so the platform's own bar agrees with ours.

Coordinates are thousandths of frame width; `scale` adapts weights to the display width.
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DEFAULT_PALETTE = ["#E0A458", "#8FA8FF", "#4FD1B5", "#C59BFF", "#66D4F2",
                   "#FFD84D", "#FF7A7A", "#9BE07A", "#F08A62"]

# up = 1 when the ribbon sits on the bottom edge (rider and label above it), 0 on the top edge.
FRAME = {
    "up": "place==1",
    "rh": "6.2*scale",
    "ry": "up*(H-lift-rh)+(1-up)*lift",
}
# Rider: a grid of pu-sized cells, 10 wide and 5 tall, beside the ribbon at the playhead.
RIDER = {
    "pu": "1.5*scale",
    "hop": "(1-quiet)*sin(pi*clip(elapsed/0.45))*3*scale",
    "cx": "min(max(1000*p-5*pu,1),999-10*pu)",
    "cy0": "up*(ry-5*pu-1.2*scale)+(1-up)*(ry+rh+1.6*scale)",
    "cy": "cy0-(2*up-1)*hop",
    "step": "(1-quiet)*(floor(t*5)%2)*(elapsed>0.45)*(b-t>0.3)",
}
# Text has three volumes. Before a cut the coming name whispers where the rider will arrive ("next");
# on the cut it is said at reading size beside the rider; after `hold` seconds it either leaves
# ("leave") or shrinks into a small tag the rider carries for the rest of the chapter ("whisper").
LABEL = {
    "shrink": "(after==1)*ease(clip((elapsed-hold)/0.6))",
    "gone": "(after==0)*clip((elapsed-hold)/0.8)",
    "cede": "(next==1)*(label<2)*(k<m-1)*clip((lead-(b-t))/0.6)",
    "fade": "(0.6+0.4*clip(elapsed/0.12))*(1-gone)*mix(1,0.7,shrink)*(1-cede)",
    "ax": "min(max(1000*left-5*pu,1),999-10*pu)",
    "hx": "mix(ax,cx,shrink)",
    "flip": "hx>820",
    "lx": "mix(hx+12*pu,hx-2*pu,flip)",
    "lyc": "cy0+2.5*pu",
    "gap": "(label==0)*mix(16,11,shrink)*scale",
    "ns": "mix(11,7.5,shrink)*scale",
}
# The coming chapter, `lead` seconds before its cut, at the place its name will appear.
NEXT = {
    "ax": "min(max(1000*left-5*pu,1),999-10*pu)",
    "flip": "ax>820",
    "lx": "mix(ax+12*pu,ax-2*pu,flip)",
    "lyc": "cy0+2.5*pu",
    "gap": "(label==0)*16*scale",
    "soon": "clip((lead-(a-t))/0.6)",
}


def lets(*parts, **extra):
    out = {}
    for part in parts:
        out.update(part)
    out.update(extra)
    return out


def scene(palette, rider="crab", place="top", label="number + name", after="leave", hold=3.2, nxt="hide"):
    layers = []
    gap = "1.6*scale"
    # 0. A faint shade along the edge for bright footage (three nested boxes).
    layers.append({
        "draw": "box", "each": 3,
        "let": lets(FRAME, depth="(rh+lift+14*scale)*(i+1)/3", sy="up*(H-depth)"),
        "x": 0, "w": 1000, "y": "sy", "h": "depth",
        "color": "#000000", "opacity": "shade*0.12", "when": "shade>0",
    })
    # 1. Chapter segments in their own hue: past solid, future a faint tint of what is coming.
    layers.append({
        "draw": "box", "each": "chapter", "let": lets(FRAME, g=f"(i>0)*{gap}"),
        "x": "1000*left+g", "w": f"1000*(right-left)-g", "y": "ry", "h": "rh",
        "color": palette, "opacity": "mix(future,past,right<=p)",
    })
    # 2. The active chapter fills in its own hue up to the playhead.
    layers.append({
        "draw": "box", "each": "chapter", "let": lets(FRAME, g=f"(i>0)*{gap}"),
        "x": "1000*left+g", "w": "max(0,1000*(p-left)-g)", "y": "ry", "h": "rh",
        "color": palette, "opacity": 0.95, "when": "active",
    })
    # 3. Playhead needle: exact position, one notch wider than the ribbon.
    layers.append({
        "draw": "box", "let": FRAME,
        "x": "1000*p-0.9*scale", "w": "1.8*scale", "y": "ry-up*1.4*scale", "h": "rh+1.4*scale",
        "color": "#FFFFFF", "opacity": 0.9,
    })
    # 4+. Rider.
    when = {"crab": "rider==0", "dot": "rider==1"}
    cells = [  # (x, y, w, h, colour) in rider cells; "c" = chapter hue
        (2, 0, 6, 4, "c"),            # body
        (0, 2, 10, 1, "c"),           # claws
        (3, 1, 1, 1, "#1B1B1F"),      # eyes
        (6, 1, 1, 1, "#1B1B1F"),
    ]
    for x, y, w, h, color in [(2.4, 0.4, 6, 4, "#000000")] + cells:
        layers.append({
            "draw": "box", "each": "chapter", "let": lets(FRAME, RIDER),
            "x": f"cx+{x}*pu", "y": f"cy+{y}*pu", "w": f"{w}*pu", "h": f"{h}*pu",
            "color": palette if color == "c" else color,
            "opacity": 0.35 if color == "#000000" else 1,
            "when": f"active*({when['crab']})",
        })
    for j, (xa, xb) in enumerate(((2, 3), (4, 4), (5, 5), (7, 6))):
        # Legs step on alternate fifths of a second; the inner pair stays put.
        layers.append({
            "draw": "box", "each": "chapter", "let": lets(FRAME, RIDER),
            "x": f"cx+mix({xa},{xb},step)*pu", "y": "cy+4*pu", "w": "pu", "h": "pu",
            "color": palette, "when": f"active*({when['crab']})",
        })
    layers.append({
        "draw": "ellipse", "each": "chapter", "let": lets(FRAME, RIDER),
        "x": "cx+3*pu", "y": "cy+1*pu", "w": "4*pu", "h": "4*pu",
        "color": palette, "when": f"active*({when['dot']})",
    })
    # Labels: number and name, name, or none (films that title their own chapters on screen should
    # not repeat them at reading size; "whisper" with a short hold, or "never").
    for shadow in (True, False):
        off = "0.9*scale" if shadow else "0"
        ink, ghost = ("#000000", "#000000") if shadow else ("#FFFFFF", palette)
        alpha = lambda a: f"fade*{0.5 if shadow else a}"  # noqa: E731
        base = {"each": "chapter", "let": lets(FRAME, RIDER, LABEL), "y": f"lyc+{off}", "maxWidth": "150*scale"}
        num_size = "mix(10,7,shrink)*scale"
        layers.append({"draw": "text", "field": "number", "align": "left", **base,
                       "x": f"lx+{off}", "size": num_size, "color": ink, "opacity": alpha(0.7),
                       "when": "active*(label==0)*(flip==0)"})
        layers.append({"draw": "text", "field": "short", "align": "left", **base,
                       "x": f"lx+gap+{off}", "size": "ns", "color": ghost, "opacity": alpha(1),
                       "when": "active*(label<2)*(flip==0)"})
        # Near the right edge the label sits on the rider's left and reads name, then number.
        layers.append({"draw": "text", "field": "short", "align": "right", **base,
                       "x": f"lx-gap+{off}", "size": "ns", "color": ghost, "opacity": alpha(1),
                       "when": "active*(label<2)*flip"})
        layers.append({"draw": "text", "field": "number", "align": "right", **base,
                       "x": f"lx+{off}", "size": num_size, "color": ink, "opacity": alpha(0.7),
                       "when": "active*(label==0)*flip"})
        # Coming next: the following chapter's name, faint, where it will be said.
        nbase = {"each": "chapter", "let": lets(FRAME, RIDER, NEXT), "y": f"lyc+{off}", "maxWidth": "150*scale",
                 "size": "9*scale", "color": ghost,
                 "opacity": f"soon*{0.3 if shadow else 0.5}"}
        layers.append({"draw": "text", "field": "short", "align": "left", **nbase, "x": f"lx+gap+{off}",
                       "when": "(i==k+1)*(next==1)*(label<2)*(a-t<lead)*(flip==0)"})
        layers.append({"draw": "text", "field": "short", "align": "right", **nbase, "x": f"lx-gap+{off}",
                       "when": "(i==k+1)*(next==1)*(label<2)*(a-t<lead)*flip"})
    return {
        "version": 2,
        "name": "Phase Ribbon",
        "note": "Quiet chapter progress bar: per-chapter hues on a thin edge ribbon, a small rider at the "
                "playhead, the chapter name only for a few seconds after each cut. Authored by the host "
                "maintainer, not by a sealed commission.",
        "edge": "@place",
        "band": 70,
        "controls": {
            "place": {"type": "choice", "label": "Edge", "value": place, "options": ["top", "bottom"],
                      "help": "Top keeps clear of subtitles and lower thirds"},
            "rider": {"type": "choice", "label": "Rider", "value": rider, "options": ["crab", "dot", "none"],
                      "help": "What walks with the playhead"},
            "label": {"type": "choice", "label": "Chapter name", "value": label,
                      "options": ["number + name", "name", "never"],
                      "help": "Shown beside the rider for a few seconds after each cut"},
            "after": {"type": "choice", "label": "After the name", "value": after, "options": ["leave", "whisper"],
                      "help": "Leave the frame, or shrink into a small tag the rider carries"},
            "hold": {"type": "number", "label": "Name time", "value": hold, "min": 0, "max": 8, "step": 0.2,
                     "help": "Seconds at reading size after a cut"},
            "next": {"type": "choice", "label": "Coming next", "value": nxt, "options": ["hide", "show"],
                     "help": "Faint name of the next chapter where it will appear"},
            "lead": {"type": "number", "label": "Next lead", "value": 4, "min": 1, "max": 12, "step": 0.5,
                     "help": "Seconds before the cut that the coming name appears"},
            "past": {"type": "number", "label": "Past", "value": 0.72, "min": 0.3, "max": 1, "step": 0.02},
            "future": {"type": "number", "label": "Future tint", "value": 0.26, "min": 0.08, "max": 0.6,
                       "step": 0.02},
            "scale": {"type": "number", "label": "Size", "value": 1.0, "min": 0.6, "max": 2.4, "step": 0.05,
                      "help": "Raise it for portrait or small frames"},
            "lift": {"type": "number", "label": "Edge inset", "value": 0, "min": 0, "max": 120, "step": 2},
            "shade": {"type": "number", "label": "Edge shade", "value": 0.3, "min": 0, "max": 1, "step": 0.05},
        },
        "layers": layers,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--out", default=str(ROOT/"commission"/"baseline"/"phase-ribbon.json"))
    ap.add_argument("--palette", help="comma-separated #RRGGBB, one per chapter (cycled)")
    ap.add_argument("--rider", default="crab", choices=["crab", "dot", "none"])
    ap.add_argument("--place", default="top", choices=["top", "bottom"])
    ap.add_argument("--label", default="number + name", choices=["number + name", "name", "never"])
    ap.add_argument("--after", default="leave", choices=["leave", "whisper"])
    ap.add_argument("--hold", type=float, default=3.2)
    ap.add_argument("--next", default="hide", choices=["hide", "show"])
    args = ap.parse_args()
    palette = args.palette.split(",") if args.palette else DEFAULT_PALETTE
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(scene(palette, args.rider, args.place, args.label, args.after, args.hold, args.next), ensure_ascii=False, indent=1) + "\n",
                   encoding="utf8", newline="\n")
    print(out)


if __name__ == "__main__":
    main()
