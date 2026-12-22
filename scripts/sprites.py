#!/usr/bin/env python3
"""Compile a small pixel sprite into scene-language box layers, as few as possible.

A sprite is drawn from rows of characters. Each character names an ink from a legend; "." is empty.
Up to two poses (a, b) may be given: cells the poses share are drawn always, the rest only in their
pose, selected by a formula. Equal cells are merged into the largest rectangles a greedy pass finds
(rows first, then identical runs stacked), so a 12x8 sprite usually costs 8-16 layers.

Layers carry no `each`: the renderer then colours a palette array by the current chapter, so a rider
costs one mark per layer whatever the chapter count.
"""


def rects(cells):
    """Cover a set of (x, y) cells by few rectangles (x, y, w, h): the better of a row-first and a
    column-first greedy pass."""
    rows = _greedy(cells)
    cols = [(x, y, w, h) for y, x, h, w in _greedy({(y, x) for x, y in cells})]
    return cols if len(cols) < len(rows) else rows


def _greedy(cells):
    left = set(cells)
    out = []
    for y, x in sorted((y, x) for x, y in left):
        if (x, y) not in left:
            continue
        w = 1
        while (x + w, y) in left:
            w += 1
        h = 1
        while all((x + j, y + h) in left for j in range(w)):
            h += 1
        for j in range(w):
            for k in range(h):
                left.discard((x + j, y + k))
        out.append((x, y, w, h))
    return out


def cells(grid):
    """{ink: set of (x, y)} for one pose."""
    out = {}
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch not in ". ":
                out.setdefault(ch, set()).add((x, y))
    return out


def layers(grid, legend, let, x="rx", y="ry", unit="pu", when="1", pose=None, alt=None, opacity=None, fill=None):
    """Box layers drawing `grid` (and its other pose `alt`, shown where `pose` is nonzero).

    legend maps a character to a colour: a hex string, a palette list, or "@control".
    x, y: names (in let) of the sprite's top-left corner; unit: the pixel size.
    opacity: optional {char: opacity}.
    fill: optional character painted first under the whole silhouette, so the other inks are drawn
    over it (opaque details inside a body then cost no extra rectangles).
    """
    out = []
    a = cells(grid)
    b = cells(alt) if alt else a
    if fill:
        # The fill covers only what both poses share, so it never splits by pose.
        shared = set().union(*a.values()) & set().union(*b.values())
        base = shared | (a.get(fill, set()) & b.get(fill, set()))
        a, b = dict(a), dict(b)
        a[fill] = base | a.get(fill, set())
        b[fill] = base | b.get(fill, set())
    groups = []
    for ch in sorted(set(a) | set(b), key=lambda ch: (ch != fill, ch)):
        ca, cb = a.get(ch, set()), b.get(ch, set())
        groups.append((ch, ca & cb, "1"))
        if alt:
            groups.append((ch, ca - cb, f"(1-({pose}))"))
            groups.append((ch, cb - ca, f"({pose})"))
    for ch, group, gate in groups:
        for cx, cy, w, h in rects(group):
            layer = {"draw": "box", "let": let, "x": f"{x}+{cx}*{unit}", "y": f"{y}+{cy}*{unit}",
                     "w": f"{w}*{unit}" if w > 1 else unit, "h": f"{h}*{unit}" if h > 1 else unit,
                     "color": legend[ch], "when": when if gate == "1" else f"{when}*{gate}"}
            if opacity and ch in opacity:
                layer["opacity"] = opacity[ch]
            out.append(layer)
    return out


def size(grid):
    return max(len(r) for r in grid), len(grid)
