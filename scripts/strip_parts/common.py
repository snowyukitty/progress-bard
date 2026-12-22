"""Shared geometry, labels, needle and controls for Title Strip skins.

Every skin is a function  skin(spec, names, tall, thin) -> Skin  where `spec` is a resolved palette
(palettes.resolve) and the result carries the layers, the skin's own controls, a one-line note and the
names of the strip's outer and picture-side edges, so a rider can stand beside it.

Conventions shared by all skins (coordinates in thousandths of the frame width):
  up   1 when the strip sits on the bottom edge (place == "bottom"), else 0
  bh   strip height (tall with names, thin without), by its top, mid its middle
  sx, sw, px   a segment's left edge and width, and the playhead, all in x units
Controls every skin offers: names, tall, thin, text, played, ground, dim (the desk sliders), so a
take can move between skins and keep its tuning.
"""
from dataclasses import dataclass, field

WORDS = ["bar", "title", "short"]   # new skins write words only: never a number or an emoji


def lets(*parts, **extra):
    out = {}
    for part in parts:
        out.update(part)
    out.update(extra)
    return out


@dataclass
class Skin:
    layers: list
    controls: dict
    note: str
    top: str = "by"           # formula for the strip's upper edge (rider anchors here on the top edge)
    bottom: str = "by+bh"     # and its lower edge
    frame: dict = field(default_factory=dict)   # the lets a rider may reuse (must define up)


def needed(lets_, formulas):
    """The part of an ordered let dict that `formulas` depend on (directly or through other lets),
    in its original order: a rider repeated per colour then pays only for what it reads."""
    import re
    want, todo = set(), [f for f in formulas]
    while todo:
        for name in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", str(todo.pop())):
            if name in lets_ and name not in want:
                want.add(name)
                todo.append(lets_[name])
    return {k: v for k, v in lets_.items() if k in want}


def frame(extra_height="0"):
    """The strip's vertical frame. extra_height: formula added to bh for skins that grow (tabs)."""
    return {"up": "place==1", "bh": "mix(tall,thin,names==1)*scale",
            "by": f"up*(H-lift-bh-({extra_height}))+(1-up)*lift", "mid": "by+bh/2"}


def segment(base, gap="(i>0)*1.2*scale"):
    """Per-chapter lets: g gap before the segment, sx/sw its drawn span, cxm its centre, px the playhead."""
    return lets(base, g=gap, sx="1000*left+g", sw="1000*(right-left)-g", cxm="sx+sw/2", px="1000*p")


def labels(spec, seg, y="mid", max_width="sw-6*scale", size="text*bh", x="cxm"):
    """Chapter names inside their segments, changing ink exactly where the fill passes under them.

    Three text layers (one per chapter each): a soft halo copy and the light ink on unplayed ground,
    the dark ink on played colour. All gated by names == 0 ("inside").
    """
    name = {"draw": "text", "field": "fit", "order": WORDS, "align": "center", "x": x, "y": y,
            "size": size, "maxWidth": max_width}
    unplayed = {**name, "each": "chapter", "let": seg, "clipLeft": "max(sx,px)", "clipRight": "sx+sw",
                "when": "(names==0)*(px<sx+sw)"}
    return [
        {**unplayed, "x": f"{x}+0.6*scale", "y": f"{y}+0.6*scale", "color": spec["halo"],
         "opacity": spec["halo_opacity"]},
        {**unplayed, "color": spec["paper"], "opacity": "mix(0.84,0.98,active)"},
        {**name, "each": "chapter", "let": seg, "color": spec["ink"], "opacity": 0.94,
         "clipLeft": "sx", "clipRight": "min(sx+sw,px)", "when": "(names==0)*(px>sx)"},
    ]


def needle(spec, base, y="by", h="bh", w="1.6*scale", backed=True):
    """The playhead: a thin line at exactly t/d, over a soft contrasting backing so it never vanishes."""
    out = []
    if backed:
        out.append({"draw": "box", "let": base, "x": f"1000*p-({w})*1.1", "w": f"({w})*2.2", "y": y, "h": h,
                    "color": spec["halo"], "opacity": 0.3})
    out.append({"draw": "box", "let": base, "x": f"1000*p-({w})/2", "w": w, "y": y, "h": h,
                "color": spec["needle"], "opacity": 0.96})
    return out


def controls(spec, names, tall, thin, text=0.56, tall_min=10):
    return {
        "names": {"type": "choice", "label": "Names", "value": names, "options": ["inside", "none"],
                  "help": "Names inside the segments, or a narrow bar without text"},
        "tall": {"type": "number", "label": "Strip height", "value": tall, "min": tall_min, "max": 50, "step": 1,
                 "help": "With names; thousandths of frame width (16 = 31 px at 1080p)"},
        "thin": {"type": "number", "label": "Narrow height", "value": thin, "min": 5, "max": 16, "step": 0.5,
                 "help": "Without names (7 = 13 px at 1080p)"},
        "text": {"type": "number", "label": "Name size", "value": text, "min": 0.3, "max": 0.7, "step": 0.02,
                 "help": "Share of the strip height"},
        "played": {"type": "number", "label": "Played", "value": spec["played"], "min": 0.4, "max": 1, "step": 0.02},
        "ground": {"type": "number", "label": "Ground", "value": spec["ground_opacity"], "min": 0.1, "max": 0.85,
                   "step": 0.02},
        "dim": {"type": "number", "label": "Unplayed hue", "value": spec["dim"], "min": 0, "max": 0.6, "step": 0.02,
                "help": "How much of the chapter's hue shows before it is played"},
    }


def budget(scene, chapters):
    """What a scene costs against the language's limits, counted the way the renderer counts."""
    count = lambda layer: chapters if layer.get("each") == "chapter" else layer.get("each", 1)
    layers = scene["layers"]
    return {"layers": len(layers), "marks": sum(count(x) for x in layers),
            "text": sum(count(x) for x in layers if x["draw"] == "text"),
            "fits": len(layers) <= 64 and sum(count(x) for x in layers) <= 1600
            and sum(count(x) for x in layers if x["draw"] == "text") <= 200}
