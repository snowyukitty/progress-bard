"""Riders: small companions at the playhead, one gesture at each chapter cut.

The shared contract (every rider, built in or drawn by a creator):
  * small: at most 16 x 10 pixels of 1.5 * scale units, so about 24 x 15 thousandths of the width;
  * at the playhead, on the picture side of the strip, clamped inside the frame, never over a label;
    it pauses for the last quarter second of a chapter and catches up on the cut;
  * an idle motion between two poses while it walks, resting just before a cut and while quiet;
  * one gesture at each cut (hop, spring, bob or swing), settled within half a second; flash pixels
    (F) show only during that gesture;
  * reduced motion (quiet = 1) keeps the rider still apart from following the playhead;
  * at most 24 layers; only the chapter-coloured boxes repeat, once per palette colour (the
    renderer cycles a colour list by repetition), the inks are drawn once, so any rider fits beside
    any skin whatever the chapter count.

A rider is drawn from rows of characters:
  C  the current chapter's colour      I  ink (eyes, wheels, outline)
  H  highlight (windows, foam, shine)  F  flash: highlight shown only during the cut gesture
  .  empty
Two poses may be given (the second for the idle step). The crab is the 0.6 original, kept exact.

A creator's own rider is a small text file (see examples/riders/cat.txt):

    name: cat
    gesture: hop
    ...CC.CC...
    ...
    (blank line, then an optional second pose of the same size)
"""
from pathlib import Path

try:
    from . import common
except ImportError:  # imported as a top-level module
    import common
import sprites

INK, HIGHLIGHT = "#1B1B1F", "#FFF9EE"
MAX_W, MAX_H, MAX_LAYERS = 16, 10, 24
MAX_COLOUR_LAYERS = 10   # chapter-coloured boxes repeat once per palette colour: keep a film palette affordable
GESTURES = ("hop", "spring", "bob", "swing")


def crab(palette, frame, top, bottom, when):
    """The pixel crab under (or, on the bottom edge, over) the strip at the playhead, with a soft shadow.

    top/bottom: the strip's upper and lower edge. It hops once at each cut and steps its outer legs
    while it walks; legs rest just before a cut and while quiet.
    """
    rid = common.lets(frame, pu="1.5*scale", rx="min(max(1000*p-5*pu,1),999-10*pu)",
                      ry0=f"up*({top}-5*pu-1.4*scale)+(1-up)*({bottom}+1.6*scale)",
                      hop="(1-quiet)*sin(pi*clip(elapsed/0.45))*3*scale", ry="ry0-(2*up-1)*hop",
                      step="(1-quiet)*(floor(t*5)%2)*(elapsed>0.45)*(b-t>0.3)")
    layers = []
    for x, y, w, h, color in ((2.4, 0.4, 6, 4, "#000000"), (2, 0, 6, 4, "c"), (0, 2, 10, 1, "c"),
                              (3, 1, 1, 1, "#1B1B1F"), (6, 1, 1, 1, "#1B1B1F")):
        layers.append({"draw": "box", "each": "chapter", "let": rid, "x": f"rx+{x}*pu", "y": f"ry+{y}*pu",
                       "w": f"{w}*pu", "h": f"{h}*pu", "color": palette if color == "c" else color,
                       "opacity": 0.35 if color == "#000000" else 1, "when": f"active*{when}"})
    for xa, xb in ((2, 3), (4, 4), (5, 5), (7, 6)):
        layers.append({"draw": "box", "each": "chapter", "let": rid, "x": f"rx+mix({xa},{xb},step)*pu",
                       "y": "ry+4*pu", "w": "pu", "h": "pu", "color": palette, "when": f"active*{when}"})
    return layers


# name: (suits, gesture, pose a, pose b or None)
BUILT_IN = {
    "loaf": ("baking, bread, slow craft", "spring", [
        "...H...H...",
        "...CCCCC...",
        "..CCCHHCC..",
        ".CCCCCCCCC.",
        ".CCICCCICC.",
        ".CCCCCCCCC.",
        ".IIIIIIIII.",
    ], [
        "....H.H....",
        "...CCCCC...",
        "..CCCHHCC..",
        ".CCCCCCCCC.",
        ".CCICCCICC.",
        ".CCCCCCCCC.",
        ".IIIIIIIII.",
    ]),
    "tram": ("trains, transit, city journeys", "bob", [
        "....FFFF....",
        "....IIII....",
        ".....II.....",
        ".CCCCCCCCCC.",
        ".CCHHCCHHCH.",
        ".CCCCCCCCCC.",
        ".IIIIIIIIII.",
        "..II....II..",
    ], [
        "....FFFF....",
        "....IIII....",
        ".....II.....",
        ".CCCCCCCCCC.",
        ".CCHHCCHHCH.",
        ".CCCCCCCCCC.",
        ".IIIIIIIIII.",
        "...II..II...",
    ]),
    "lantern": ("night markets, festivals, evening walks", "swing", [
        "....II....",
        "...IIII...",
        "..CCHHCC..",
        ".CCFHHFCC.",
        ".CCFHHFCC.",
        "..CCCCCC..",
        "...IIII...",
        "....CC....",
    ], [
        "....II....",
        "...IIII...",
        "..CCHHCC..",
        ".CCFHHFCC.",
        ".CCFHHFCC.",
        "..CCCCCC..",
        "...IIII...",
        ".....CC...",
    ]),
    "boat": ("sea, rivers, coast, sailing", "bob", [
        ".....CC.....",
        "....CCHC....",
        "...CCCHCC...",
        ".CCCCCCCCCC.",
        "..CCCCCCCC..",
        "...IIIIII...",
        ".HH..HH..HH.",
    ], [
        ".....CC.....",
        "....CCHC....",
        "...CCCHCC...",
        ".CCCCCCCCCC.",
        "..CCCCCCCC..",
        "...IIIIII...",
        "..HH..HH..HH",
    ]),
    "sprout": ("nature, gardens, hiking, seasons", "hop", [
        ".CCC..CCC.",
        ".CCH..HCC.",
        "....CC....",
        "..CCCCCC..",
        "..CICCIC..",
        "..CCCCCC..",
        "...I..I...",
    ], [
        ".CCC..CCC.",
        ".CCH..HCC.",
        "....CC....",
        "..CCCCCC..",
        "..CICCIC..",
        "..CCCCCC..",
        "..I....I..",
    ]),
    "bot": ("code, study, tech explainers", "hop", [
        "...FHHF...",
        "....II....",
        ".CCCCCCCC.",
        ".CIIIIIIC.",
        ".CIHIIHIC.",
        ".CCCCCCCC.",
        "..II..II..",
    ], [
        "...FHHF...",
        "....II....",
        ".CCCCCCCC.",
        ".CIIIIIIC.",
        ".CIHIIIIC.",
        ".CCCCCCCC.",
        "...II..II.",
    ]),
    "runner": ("sport, running, challenges", "hop", [
        "....CCC...",
        "....HHI...",
        "...CCCC...",
        "..CCCCCC..",
        "...CCCC...",
        "...IIII...",
        "..I....I..",
        ".HH....HH.",
    ], [
        "....CCC...",
        "....HHI...",
        "...CCCC...",
        "..CCCCCC..",
        "...CCCC...",
        "...IIII...",
        "....II....",
        "...HH.HH..",
    ]),
}
NAMES = ["crab"] + list(BUILT_IN)
SUITS = {"crab": "anything; the original companion", **{k: v[0] for k, v in BUILT_IN.items()}}


def check_grid(name, pose_a, pose_b=None, gesture="hop"):
    """Raise ValueError unless the grids keep the rider contract."""
    if gesture not in GESTURES:
        raise ValueError(f"rider {name}: gesture must be one of {', '.join(GESTURES)}")
    for pose in filter(None, (pose_a, pose_b)):
        if not pose or len(pose) > MAX_H or len({len(r) for r in pose}) != 1 or len(pose[0]) > MAX_W:
            raise ValueError(f"rider {name}: each pose must be 1-{MAX_H} rows of one length up to {MAX_W}")
        bad = {ch for row in pose for ch in row} - set("CIHF.")
        if bad:
            raise ValueError(f"rider {name}: unknown pixel characters {''.join(sorted(bad))} (use C I H F .)")
    if pose_b and (len(pose_b) != len(pose_a) or len(pose_b[0]) != len(pose_a[0])):
        raise ValueError(f"rider {name}: both poses must be the same size")


def grid_rider(colours, frame, top, bottom, when, pose_a, pose_b=None, gesture="hop", name="rider"):
    """Layers for a pixel rider at the playhead (the shared contract above)."""
    check_grid(name, pose_a, pose_b, gesture)
    gw, gh = len(pose_a[0]), len(pose_a)
    move = {
        "hop": ("0", "(1-quiet)*sin(pi*u0)*3*scale"),
        "spring": ("0", "(1-quiet)*16*u0*u0*(1-u0)*(1-u0)*2.2*scale"),
        "bob": ("0", "(1-quiet)*(sin(pi*u0)*1.6*scale+0.35*pu*sin(t*2.8)*(b-t>0.3))"),
        "swing": ("(1-quiet)*sin(u0*tau)*(1-u0)*1.8*pu", "0"),
    }[gesture]
    # The rider pauses for the last quarter second of a chapter and catches up on the cut, so the cut
    # stands out from the frames before it (contract P4) even on a narrow strip with many chapters.
    frame = common.needed(frame, ["up", top, bottom])
    let = common.lets(frame, pu="1.5*scale", u0="clip(elapsed/0.5)",
                      ph="1000*min(p,max(a,b-0.25)/d)",
                      rx0=f"min(max(ph-{gw / 2}*pu,1),999-{gw}*pu)", dx=move[0],
                      rx=f"min(max(rx0+dx,1),999-{gw}*pu)", ry0=f"up*({top}-{gh}*pu-1.4*scale)+(1-up)*({bottom}+1.6*scale)",
                      hop=move[1], ry="ry0-(2*up-1)*hop",
                      step="(1-quiet)*(floor(t*5)%2)*(elapsed>0.5)*(b-t>0.3)",
                      flash="(1-quiet)*(elapsed<0.5)")
    legend = {"C": list(colours), "I": INK, "H": HIGHLIGHT, "F": HIGHLIGHT}
    def rest(pose):
        # A flash pixel inside the body is body colour at rest; one outside it is empty.
        body = set("CIH")
        return ["".join(("C" if 0 < x < len(row) - 1 and row[x - 1] in body and row[x + 1] in body else ".")
                        if ch == "F" else ch for x, ch in enumerate(row)) for row in pose]
    body_a = rest(pose_a)
    body_b = rest(pose_b) if pose_b else None
    only_f = lambda pose: [r.replace("C", ".").replace("H", ".").replace("I", ".") for r in pose]  # noqa: E731
    out = sprites.layers(body_a, legend, let, when=when, pose="step", alt=body_b, fill="C")
    out += sprites.layers(only_f(pose_a), legend, let, when=f"{when}*flash", pose="step",
                          alt=only_f(pose_b) if pose_b else None)
    # A soft shadow under the silhouette both poses share, offset down-right, when it still fits.
    both = [["S" if a != "." and (not body_b or body_b[y][x] != ".") else "." for x, a in enumerate(row)]
            for y, row in enumerate(body_a)]
    shadow = sprites.layers(["".join(r) for r in both], {"S": "#000000"}, let, x="rx+0.4*pu", y="ry+0.4*pu",
                            when=when, opacity={"S": 0.3})
    if len(out) + len(shadow) <= MAX_LAYERS:
        out = shadow + out
    n = len(colours)
    for layer in out:
        layer["let"] = common.needed(layer["let"], [layer[k] for k in ("x", "y", "w", "h", "when")])
        # The renderer cycles a colour list by repetition index, so a chapter-coloured box repeats
        # once per palette colour and shows only the current chapter's (k % n); this costs n marks,
        # not one per chapter. Fixed inks are drawn once.
        if isinstance(layer["color"], list) and n > 1:
            layer["each"] = n
            layer["when"] = f"(k%{n}==i)*{layer['when']}"
    colour_layers = sum(isinstance(x["color"], list) for x in out)
    if colour_layers > MAX_COLOUR_LAYERS:
        raise ValueError(f"rider {name} needs {colour_layers} chapter-coloured boxes (at most {MAX_COLOUR_LAYERS}): "
                         "use fewer separate C areas, or ink (I) for small details")
    if len(out) > MAX_LAYERS:
        raise ValueError(f"rider {name} needs {len(out)} layers (at most {MAX_LAYERS}): merge pixels or drop a pose")
    return out


def read_rider(path):
    """(name, gesture, pose a, pose b) from a creator's rider file."""
    try:
        text = Path(path).read_text(encoding="utf8")
    except (OSError, UnicodeDecodeError) as e:
        raise ValueError(f"cannot read rider file {path}: {e}") from None
    meta, poses, current = {}, [], []
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("#"):
            continue
        if ":" in line and not set(line) <= set("CIHF."):
            key, value = line.split(":", 1)
            meta[key.strip().lower()] = value.strip()
        elif line:
            current.append(line)
        elif current:
            poses.append(current)
            current = []
    if current:
        poses.append(current)
    if not 1 <= len(poses) <= 2:
        raise ValueError(f"{path}: give one or two poses separated by a blank line")
    name = meta.get("name", Path(path).stem)
    if not name or name in NAMES or name == "none":
        raise ValueError(f"{path}: give the rider its own name (not empty, none or a built-in rider)")
    return name, meta.get("gesture", "hop"), poses[0], poses[1] if len(poses) > 1 else None


def build(rider, colours, frame, top, bottom, when):
    """Layers for a rider by name (built in) or by path (a creator's file)."""
    if rider == "crab":
        return crab(list(colours), frame, top, bottom, when)
    if rider in BUILT_IN:
        _, gesture, a, b = BUILT_IN[rider]
        return grid_rider(colours, frame, top, bottom, when, a, b, gesture, rider)
    if Path(rider).is_file():
        name, gesture, a, b = read_rider(rider)
        return grid_rider(colours, frame, top, bottom, when, a, b, gesture, name)
    raise ValueError(f"unknown rider {rider!r}; choose from {', '.join(NAMES)}, none, or a rider file")


def label(rider):
    """The rider's display name (a file's own name line, or its stem)."""
    if rider in NAMES or rider == "none":
        return rider
    if not Path(rider).is_file():
        raise ValueError(f"unknown rider {rider!r}; choose from {', '.join(NAMES)}, none, or a rider file")
    return read_rider(rider)[0]
