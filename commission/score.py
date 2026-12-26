"""Progress Bard scenes: closed arithmetic expressions and deterministic drawing.

Version 1 is the original language. Version 2 adds creator-facing controls,
reserved regions, a master opacity, a reduced-motion switch, revision lineage
and colour emoji. A version 1 scene renders exactly as it did before."""
import ast
import hashlib
import json
import math
import os
import operator as op
import re
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

try:
    import regex as _regex
except ImportError:
    _regex = None


def fit_label(text, font, budget):
    """Return a whole-grapheme prefix plus ellipsis, or omit if safety is uncertain."""
    if _regex is not None:
        parts = _regex.findall(r"\X", text)
    elif re.fullmatch(r"[ -~\u3400-\u4dbf\u4e00-\u9fff]+", text):
        parts = list(text)
    else:
        return ""
    left, right = 0, min(80, len(parts))
    while left < right:
        mid = (left+right+1)//2
        candidate = "".join(parts[:mid])
        if len(candidate) <= 80 and font.getlength(candidate+"…") <= budget:
            left = mid
        else:
            right = mid-1
    return "".join(parts[:left])+"…" if left else ""


EMOJI = r"\p{Emoji_Presentation}|\uFE0F|\u20E3|\p{Regional_Indicator}"


def is_emoji(grapheme):
    """True for a grapheme that should come from a colour emoji face."""
    if _regex is not None:
        return bool(_regex.search(EMOJI, grapheme))
    return any(ord(c) >= 0x1F000 or c in "\uFE0F\u20E3" for c in grapheme)


def graphemes(text):
    if _regex is not None:
        return _regex.findall(r"\X", text)
    out = []
    for c in text:  # coarse fallback: keep joiners, selectors and marks with their base
        if out and (c in "\u200d\uFE0F\u20E3" or out[-1].endswith("\u200d") or 0x1F3FB <= ord(c) <= 0x1F3FF
                    or 0x0300 <= ord(c) <= 0x036F or 0x3099 <= ord(c) <= 0x309A):
            out[-1] += c
        else:
            out.append(c)
    return out


def runs(text):
    """Split text into maximal (string, emoji?) runs of whole graphemes."""
    out = []
    for g in graphemes(text):
        e = is_emoji(g)
        if out and out[-1][1] == e:
            out[-1][0] += g
        else:
            out.append([g, e])
    return [(a, b) for a, b in out]


def require(test, message):
    if not test:
        raise ValueError(message)


def num(v, lo, hi, name):
    require(type(v) in (int, float) and lo <= v <= hi, f"{name} must be between {lo} and {hi}")
    return v


def bounded(x):
    if not -1e8 <= x <= 1e8:
        raise ValueError("expression magnitude above 1e8 or non-finite")
    return x


def unit(x):
    return max(0, min(1, x))


def ease(x):
    x = unit(x)
    return x*x*(3-2*x)


BINARY = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv,
          ast.Mod: op.mod, ast.Lt: op.lt, ast.Gt: op.gt, ast.LtE: op.le,
          ast.GtE: op.ge, ast.Eq: op.eq, ast.NotEq: op.ne}
FUN = dict(sin=(math.sin, 1), cos=(math.cos, 1), sqrt=(math.sqrt, 1),
           abs=(abs, 1), floor=(math.floor, 1), ceil=(math.ceil, 1),
           min=(min, 2), max=(max, 2), clip=(unit, 1), ease=(ease, 1),
           mix=(lambda a, b, t: a+(b-a)*t, 3), atan2=(math.atan2, 2))
NAMES = set("W H pi tau t d p k m elapsed q a b left right u active i count r quiet".split())
FIELDS = {"title", "short", "label", "han", "kanji", "emoji", "number", "percent", "fit", "bar"}
# Candidates of field fit, tried in this order unless a layer gives its own. A chapter's bar label is
# a phrase written for the bar itself, so it comes first; chapters without one skip it.
FIT_ORDER = ("bar", "title", "short", "emoji", "number")


def formula(value, names):
    """Read an arithmetic tree into small fixed operations. Never run Python source."""
    if type(value) in (int, float):
        const = float(num(value, -1e8, 1e8, "constant"))
        return (lambda env: const), 1
    require(isinstance(value, str) and 0 < len(value) <= 256 and
            re.fullmatch(r"[a-zA-Z0-9_.,() +*/%<>=!-]+", value), f"invalid expression {str(value)[:60]}")
    try:
        root = ast.parse(value.strip(), mode="eval").body
    except (SyntaxError, RecursionError):
        raise ValueError("invalid arithmetic expression: " + value) from None
    cost = sum(1 for _ in ast.walk(root))
    require(cost <= 88, f"{cost} syntax nodes, the limit is 88: move parts into let variables"
            + (" (s cannot be used in let: split the curve into simpler curves instead)" if "s" in names else ""))

    def build(n):
        if isinstance(n, ast.Constant):
            return formula(n.value, names)[0]
        if isinstance(n, ast.Name) and n.id in names:
            return op.itemgetter(n.id)
        if isinstance(n, ast.UnaryOp) and type(n.op) in (ast.UAdd, ast.USub):
            x = build(n.operand)
            sign = -1 if isinstance(n.op, ast.USub) else 1
            return lambda env: sign*x(env)
        if isinstance(n, (ast.BinOp, ast.Compare)):
            if isinstance(n, ast.Compare):
                require(len(n.ops) == 1, "comparisons must have two operands")
                l, symbol, h = n.left, n.ops[0], n.comparators[0]
            else:
                l, symbol, h = n.left, n.op, n.right
            require(type(symbol) in BINARY, "unknown arithmetic operator")
            fn, low, high = BINARY[type(symbol)], build(l), build(h)
            return lambda env: bounded(fn(low(env), high(env)))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in FUN:
            fn, arity = FUN[n.func.id]
            require(len(n.args) == arity and not n.keywords, "incorrect function arguments")
            args = [build(a) for a in n.args]
            return lambda env: bounded(fn(*(x(env) for x in args)))
        raise ValueError("unknown name or forbidden operation in " + value)
    return build(root), cost


def variables(bindings, names):
    require(isinstance(bindings, dict) and len(bindings) <= 24, "let accepts at most 24 names")
    cost, compiled = 0, {}
    for name, expr in bindings.items():
        require(re.fullmatch("[a-z][a-zA-Z0-9_]{0,23}", name) and
                name not in names | set(FUN) | {"s"}, "invalid or reserved name " + name)
        try:
            compiled[name], c = formula(expr, names)
        except ValueError as exc:
            raise ValueError(f"let.{name}: {exc}") from None
        names.add(name)
        cost += c
    return compiled, cost


def check_project(project):
    require(isinstance(project, dict), "invalid project")
    duration = num(project.get("duration"), .001, 86400, "duration")
    chapters = project.get("chapters")
    require(isinstance(chapters, list) and 1 <= len(chapters) <= 500, "expected 1–500 chapters")
    last = -1
    for j, ch in enumerate(chapters):
        require(isinstance(ch, dict), f"invalid chapter {j+1}")
        start = num(ch.get("start"), 0, duration, f"chapter {j+1} start")
        require(start < duration and ((j == 0 and start == 0) or (j > 0 and start > last)),
                f"chapter {j+1} must follow the previous chapter and start before the end, with chapter 1 at 0")
        last = start
        for key in ("title", "short", "han", "kanji", "emoji", "bar"):
            v = ch.get(key, "")
            require(isinstance(v, str) and len(v) <= 256 and (key != "title" or v.strip()),
                    f"chapter {j+1} needs a nonempty title and string labels up to 256 characters")
    return project


class Layer:
    """Validate geometry, resolve expression names, and charge the worst-case work."""
    def __init__(self, raw, n, controls=None):
        controls = controls or {}
        require(isinstance(raw, dict), "layer must be a JSON object")
        kind = self.kind = raw.get("draw")
        allowed = {"box", "ellipse", "polygon", "line", "curve", "text"}
        require(kind in allowed, "unknown draw command")
        self.each = raw.get("each", 1)
        self.count = n if self.each == "chapter" else self.each
        require(type(self.count) is int and 1 <= self.count <= 500, "each must be chapter or 1–500")
        names = NAMES | {k for k, c in controls.items() if c["type"] in ("number", "choice")}
        self.bind, work = variables(raw.get("let", {}), names)
        common = {"draw", "each", "let", "when", "color", "opacity", "clipLeft", "clipRight"}
        fields = {"box": {"x","y","w","h","radius"}, "ellipse": {"x","y","w","h"},
                  "line": {"points","weight"}, "polygon": {"points"},
                  "curve": {"x","y","weight","samples"},
                  "text": {"x","y","field","literal","align","size","maxWidth","order"}}
        bad = set(raw)-common-fields[kind]
        require(not bad, f"unknown {kind} keys {sorted(bad)}")
        colors = raw.get("color", "#ffffff")
        if isinstance(colors, str):
            colors = [colors]
        if isinstance(colors, list):
            colors = [resolve(c, controls, "color") if isinstance(c, str) and c.startswith("@") else c
                      for c in colors]
        require(isinstance(colors, list) and 1 <= len(colors) <= 500 and all(
            isinstance(v, str) and re.fullmatch("#[a-fA-F0-9]{6}", v) for v in colors), "expected #RRGGBB colors")
        self.colors = [tuple(bytes.fromhex(c[1:])) for c in colors]
        defaults = dict(when=1, opacity=1, weight=1, radius=0, maxWidth=1000)
        self.params = {}
        for key in sorted((fields[kind]-{"field", "literal", "align", "points", "samples", "order"}) | {"when","opacity"}):
            self.samples = raw.get("samples", 60)
            require(type(self.samples) is int and 2 <= self.samples <= 512, "curve samples must be 2–512")
            sampled = kind == "curve" and key in ("x","y")
            require(key in raw or key in defaults, f"missing {kind}.{key}")
            try:
                self.params[key], cost = formula(raw.get(key, defaults.get(key)), names | ({"s"} if sampled else set()))
            except ValueError as exc:
                raise ValueError(f"{kind}.{key}: {exc}") from None
            work += cost * (self.samples if sampled else 1)
        # Optional horizontal clip, in the same units as x: each mark is drawn only between the two.
        self.clip = None
        if "clipLeft" in raw or "clipRight" in raw:
            self.clip = []
            for key, default in (("clipLeft", 0), ("clipRight", 1000)):
                try:
                    fn, cost = formula(raw.get(key, default), names)
                except ValueError as exc:
                    raise ValueError(f"{kind}.{key}: {exc}") from None
                self.clip.append(fn)
                work += cost
        self.points = []
        if kind in ("polygon", "line"):
            points = raw.get("points")
            require(isinstance(points, list) and (3 if kind == "polygon" else 2) <= len(points) <= 96,
                    "expected [x,y] pairs, at most 96")
            for n, pair in enumerate(points):
                require(isinstance(pair, list) and len(pair) == 2, "expected an [x,y] pair")
                try:
                    x, cx = formula(pair[0], names)
                    y, cy = formula(pair[1], names)
                except ValueError as exc:
                    raise ValueError(f"points[{n}]: {exc}") from None
                work += cx + cy
                self.points.append((x, y))
        if kind == "text":
            self.field = raw.get("field", "label")
            if isinstance(self.field, str) and self.field.startswith("@"):
                self.field = resolve(self.field, controls, "field")
            self.align = raw.get("align", "center")
            self.literal = raw.get("literal")
            require(self.field in FIELDS and self.align in ("left","center","right"),
                    "invalid label field or alignment")
            require("literal" not in raw or ("field" not in raw and isinstance(self.literal, str)
                    and 1 <= len(self.literal) <= 80), "choose literal text up to 80 characters or a field")
            # Which candidates field "fit" may try, in this order (default: all four).
            self.order = raw.get("order", list(FIT_ORDER))
            require("order" not in raw or self.field == "fit", "order applies only to field fit")
            require(isinstance(self.order, list) and 1 <= len(self.order) <= 5 and len(set(self.order)) == len(self.order)
                    and all(o in FIT_ORDER for o in self.order), "order lists bar, title, short, emoji or number")
        vertices = self.samples if kind == "curve" else len(self.points)
        self.cost = work*self.count
        self.vertices = vertices*self.count


def resolve(ref, controls, use):
    """Replace an @name reference with the control's current value."""
    name = ref[1:]
    c = controls.get(name)
    require(c is not None, f"unknown control {ref}")
    want = {"color": ("color",), "field": ("choice",), "edge": ("choice",)}[use]
    require(c["type"] in want, f"control {ref} cannot supply a {use}")
    if use == "field":
        require(set(c["options"]) <= FIELDS, f"every option of {ref} must be a text field")
    if use == "edge":
        require(set(c["options"]) <= {"top", "bottom"}, f"options of {ref} must be top or bottom")
    return c["value"]


def check_controls(raw):
    """Creator-facing knobs. Authors declare them, creators change values without formulas."""
    require(isinstance(raw, dict) and len(raw) <= 16, "controls accepts at most 16 entries")
    out = {}
    reserved = NAMES | set(FUN) | {"s"}
    for name, c in raw.items():
        require(re.fullmatch("[a-z][a-zA-Z0-9_]{0,23}", name) and name not in reserved,
                f"invalid or reserved control name {name}")
        require(isinstance(c, dict) and c.get("type") in ("number", "choice", "color"),
                f"control {name} needs type number, choice or color")
        require(not set(c) - {"type", "label", "value", "min", "max", "step", "options", "help"},
                f"unknown keys in control {name}")
        for key, size in (("label", 40), ("help", 160)):
            require(isinstance(c.get(key, ""), str) and len(c.get(key, "")) <= size,
                    f"control {name} {key} must be text up to {size} characters")
        kind, value = c["type"], c.get("value")
        if kind == "number":
            lo, hi = c.get("min"), c.get("max")
            num(lo, -1e6, 1e6, f"control {name} min")
            num(hi, -1e6, 1e6, f"control {name} max")
            require(lo < hi, f"control {name} needs min below max")
            num(value, lo, hi, f"control {name} value")
            if "step" in c:
                num(c["step"], 1e-6, hi - lo, f"control {name} step")
        elif kind == "choice":
            opts = c.get("options")
            require(isinstance(opts, list) and 2 <= len(opts) <= 8 and len(set(opts)) == len(opts) and
                    all(isinstance(o, str) and 0 < len(o) <= 24 for o in opts),
                    f"control {name} needs 2-8 distinct options of up to 24 characters")
            require(value in opts, f"control {name} value must be one of its options")
        else:
            require(isinstance(value, str) and re.fullmatch("#[a-fA-F0-9]{6}", value),
                    f"control {name} value must be #RRGGBB")
        out[name] = dict(c)
    return out


def check_reserve(raw):
    """Creator-protected regions in fractions of the whole frame. The host keeps them transparent."""
    require(isinstance(raw, list) and len(raw) <= 8, "reserve accepts at most 8 regions")
    out = []
    for j, r in enumerate(raw):
        require(isinstance(r, dict) and not set(r) - {"x", "y", "w", "h", "label"},
                f"reserve {j+1} accepts x, y, w, h and label")
        x, y, w, h = (num(r.get(k), 0, 1, f"reserve {j+1} {k}") for k in "xywh")
        require(w > 0 and h > 0 and x + w <= 1 + 1e-9 and y + h <= 1 + 1e-9, f"reserve {j+1} must lie inside the frame")
        require(isinstance(r.get("label", ""), str) and len(r.get("label", "")) <= 40, f"reserve {j+1} label too long")
        out.append((x, y, w, h))
    return out


def emoji_file(explicit=None):
    """Colour emoji face: explicit path, or a well-known system file."""
    if explicit:
        return Path(explicit)
    for f in (Path(os.getenv("WINDIR", "C:/Windows"))/"Fonts/seguiemj.ttf",
              "/System/Library/Fonts/Apple Color Emoji.ttc",
              "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf",
              "/usr/share/fonts/noto/NotoColorEmoji.ttf"):
        if Path(f).is_file():
            return Path(f)
    return None


class BlendDraw:
    """ImageDraw-compatible painter whose translucent marks blend over earlier marks of the same layer.

    Plain ImageDraw on RGBA replaces pixels, so a 40% mark punched a hole through an opaque one
    beneath it. Version 2 scenes paint translucent marks on a scratch tile and composite them.
    Opaque marks draw directly, which is pixel-identical to compositing them."""
    def __init__(self, image):
        self.image = image
        self.direct = ImageDraw.Draw(image)

    def _blend(self, method, box, args, kwargs):
        fill = kwargs.get("fill")
        if fill is None or len(fill) < 4 or fill[3] == 255:
            return getattr(self.direct, method)(*args, **kwargs)
        pad = int(kwargs.get("width", 1)) + 2
        x0, y0, x1, y1 = (math.floor(box[0])-pad, math.floor(box[1])-pad, math.ceil(box[2])+pad, math.ceil(box[3])+pad)
        x0, y0 = max(0, x0), max(0, y0)
        x1, y1 = min(self.image.width, x1), min(self.image.height, y1)
        if x1 <= x0 or y1 <= y0:
            return
        tile = Image.new("RGBA", (x1-x0, y1-y0))
        shifted = [_shift(a, -x0, -y0) for a in args]
        getattr(ImageDraw.Draw(tile), method)(*shifted, **kwargs)
        self.image.alpha_composite(tile, (x0, y0))

    def rounded_rectangle(self, xy, radius=0, **kw):
        self._blend("rounded_rectangle", xy, (xy, radius), kw)

    def ellipse(self, xy, **kw):
        self._blend("ellipse", xy, (xy,), kw)

    def polygon(self, points, **kw):
        """Fill a polygon by area coverage (nonzero rule), like the browser desk's canvas fill().

        ImageDraw.polygon also filled the pixels on the far edges, so a shape ending at y=h covered
        h+1 rows where a box of height h and the desk cover h (issue #2). Fully covered pixels of an
        opaque fill are replaced, as before; edge pixels blend by their coverage."""
        fill = kw.get("fill")
        if fill is None:
            return
        import numpy as np
        r, g, b, *alpha = fill
        alpha = alpha[0] if alpha else 255
        for x0, y0, cover in _polygon_coverage(points, self.image.width, self.image.height):
            tile = np.empty(cover.shape + (4,), dtype=np.uint8)
            tile[..., 0], tile[..., 1], tile[..., 2] = r, g, b
            tile[..., 3] = np.rint(cover*alpha).astype(np.uint8)
            self.image.alpha_composite(Image.fromarray(tile, "RGBA"), (x0, y0))

    def line(self, points, **kw):
        self._blend("line", _bounds(points), (points,), kw)

    def textbbox(self, *a, **kw):
        return self.direct.textbbox(*a, **kw)

    def text(self, xy, text, **kw):
        box = self.direct.textbbox(xy, text, font=kw.get("font"), anchor=kw.get("anchor"))
        self._blend("text", box, (xy, text), kw)


def _polygon_coverage(points, width, height, block=128):
    """Exact area coverage of a polygon on the pixel grid, like an antialiased canvas fill().

    Yields (x0, y0, coverage) blocks of at most `block` rows, coverage a float array in [0, 1]; yields
    nothing when the polygon covers nothing on the image. Signed-area accumulation, as font
    rasterizers do it: every edge adds, to each pixel it passes through, the exact area between itself
    and that pixel's right side; a running sum along the row then gives each pixel's covered area.
    Overlaps of the same direction add up and are capped at 1, reverse loops cancel (nonzero rule).
    A shape on whole pixels covers exactly what a box covers, and a thin or slanted shape keeps the
    area it has in every pixel (issue #2)."""
    import numpy as np
    pts = np.asarray(points, dtype=float).reshape(-1, 2)
    if len(pts) < 3:
        return
    r0, r1 = max(0, math.floor(pts[:, 1].min())), min(height, math.ceil(pts[:, 1].max()))
    c0, c1 = max(0, math.floor(pts[:, 0].min())), min(width, math.ceil(pts[:, 0].max()))
    if r1 <= r0 or c1 <= c0:
        return
    rows, n = r1 - r0, c1 - c0
    nxt = np.r_[1:len(pts), 0]
    xa, ya, xb, yb = pts[:, 0] - c0, pts[:, 1] - r0, pts[nxt, 0] - c0, pts[nxt, 1] - r0
    keep = ya != yb
    xa, ya, xb, yb = xa[keep], ya[keep], xb[keep], yb[keep]
    if not len(xa):
        return
    sign = np.where(yb > ya, 1.0, -1.0)
    flip = yb < ya
    x0, y0 = np.where(flip, xb, xa), np.where(flip, yb, ya)
    x1, y1 = np.where(flip, xa, xb), np.where(flip, ya, yb)
    slope = (x1 - x0)/(y1 - y0)
    # One piece per edge and pixel row it crosses.
    first = np.clip(np.floor(y0), 0, rows).astype(np.int64)
    stop = np.clip(np.ceil(y1), 0, rows).astype(np.int64)
    counts = np.maximum(stop - first, 0)
    if not counts.sum():
        return
    e = np.repeat(np.arange(len(x0)), counts)
    row = first[e] + np.arange(counts.sum()) - np.repeat(np.cumsum(counts) - counts, counts)
    ys, ye = np.maximum(row, y0[e]), np.minimum(row + 1, y1[e])
    keep = ye > ys
    e, row, ys, ye = e[keep], row[keep], ys[keep], ye[keep]
    xs, xe = x0[e] + (ys - y0[e])*slope[e], x0[e] + (ye - y0[e])*slope[e]
    d = (ye - ys)*sign[e]
    # Cut pieces where they leave the image sideways; a part outside lies on the image edge, where
    # it still covers the pixels to its right (left edge) or nothing (right edge).
    cuts = [np.zeros_like(xs), np.ones_like(xs)]
    for wall in (0.0, float(n)):
        t = np.where((xs - wall)*(xe - wall) < 0, (wall - xs)/np.where(xe != xs, xe - xs, 1), 0.0)
        cuts.append(t)
    cuts = np.sort(np.stack(cuts, axis=1), axis=1)
    ta, tb = cuts[:, :-1], cuts[:, 1:]
    piece = tb > ta
    k = np.nonzero(piece)
    src = k[0]
    pa, pb = ta[k], tb[k]
    px0 = np.clip(xs[src] + (xe[src] - xs[src])*pa, 0, n)
    px1 = np.clip(xs[src] + (xe[src] - xs[src])*pb, 0, n)
    pd = d[src]*(pb - pa)
    prow = row[src]
    lo, hi = np.minimum(px0, px1), np.maximum(px0, px1)
    lf = np.floor(lo)
    li = lf.astype(np.int64)
    hc = np.maximum(np.ceil(hi), lf + 1)
    hi_i = hc.astype(np.int64)
    narrow = hi_i <= li + 1
    stride = n + 3
    for top in range(0, rows, block):
        h = min(block, rows - top)
        sel = (prow >= top) & (prow < top + h)
        if not sel.any():
            continue
        acc = np.zeros(h*stride)
        run = np.zeros(h*stride)
        base = (prow - top)*stride
        def add(where, col, value):
            nonlocal acc
            acc += np.bincount(base[where] + col, value, h*stride)
        m = sel & narrow
        if m.any():
            mid = 0.5*(px0[m] + px1[m]) - lf[m]
            add(m, li[m], pd[m]*(1 - mid))
            add(m, li[m] + 1, pd[m]*mid)
        m = sel & ~narrow
        if m.any():
            dd, l0, h1 = pd[m], li[m], hi_i[m]
            span = 1/(hi[m] - lo[m])
            f0 = lo[m] - lf[m]
            a0 = 0.5*span*(1 - f0)**2
            f1 = hi[m] - hc[m] + 1
            am = 0.5*span*f1**2
            add(m, l0, dd*a0)
            add(m, h1, dd*am)
            two = h1 == l0 + 2
            a1 = span*(1.5 - f0)
            # pieces over exactly three pixels
            mm = np.nonzero(m)[0]
            add(mm[two], l0[two] + 1, dd[two]*(1 - a0[two] - am[two]))
            more = ~two
            if more.any():
                q = mm[more]
                add(q, l0[more] + 1, dd[more]*(a1[more] - a0[more]))
                a2 = a1[more] + (h1[more] - l0[more] - 3)*span[more]
                add(q, h1[more] - 1, dd[more]*(1 - a2 - am[more]))
                # whole pixels in between each take dd*span: a run from l0+2 up to h1-1
                run += np.bincount(base[q] + l0[more] + 2, dd[more]*span[more], h*stride)
                run -= np.bincount(base[q] + h1[more] - 1, dd[more]*span[more], h*stride)
        acc = acc.reshape(h, stride) + np.cumsum(run.reshape(h, stride), axis=1)
        cover = np.abs(np.cumsum(acc, axis=1)[:, :n])
        np.round(cover, 9, out=cover)    # whole pixels exactly 1, not 0.9999999999999999
        np.minimum(cover, 1.0, out=cover)
        if cover.any():
            yield c0, r0 + top, cover


def _bounds(points):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return min(xs), min(ys), max(xs), max(ys)


def _shift(arg, dx, dy):
    """Translate an ImageDraw coordinate argument: a point, a box or a point list."""
    if isinstance(arg, (list, tuple)) and arg and isinstance(arg[0], (list, tuple)):
        return [(x+dx, y+dy) for x, y in arg]
    if isinstance(arg, tuple) and len(arg) == 4 and all(isinstance(v, (int, float)) for v in arg):
        return (arg[0]+dx, arg[1]+dy, arg[2]+dx, arg[3]+dy)
    if isinstance(arg, tuple) and len(arg) == 2 and all(isinstance(v, (int, float)) for v in arg):
        return (arg[0]+dx, arg[1]+dy)
    return arg


class Measure:
    """Width of mixed text and emoji runs, for fitting labels."""
    def __init__(self, score, size):
        self.score, self.size = score, size

    def getlength(self, text):
        return sum(self.score.run_length(part, e, self.size) for part, e in runs(text))


def font_file(explicit=None):
    """Only the operator can specify an extra local typeface."""
    if explicit:
        choices = [explicit]
    else:
        choices = [
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            Path(os.getenv("WINDIR", "C:/Windows"))/"Fonts/msyh.ttc",
            "/System/Library/Fonts/PingFang.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    found = next((Path(f) for f in choices if Path(f).is_file()), None)
    require(found is not None, "provide --font PATH to a local TTF or TTC font")
    return found


ROOT = {1: {"version", "name", "edge", "band", "layers", "note"}}
ROOT[2] = ROOT[1] | {"controls", "reserve", "opacity", "reducedMotion", "revision"}


class Score:
    def __init__(self, project, scene, font=None, face=0, emoji_font=None):
        check_project(project)
        # What a worker process needs to build an identical Score (bard.frame_stream).
        self.args = (json.loads(json.dumps(project)), json.loads(json.dumps(scene)), font, face, emoji_font)
        require(isinstance(scene, dict) and scene.get("version") in ROOT, "expected a version 1 or 2 scene")
        self.version = scene["version"]
        extra = set(scene) - ROOT[self.version]
        require(not extra, f"unknown scene keys {sorted(extra)}" +
                (", which need version 2" if not extra - ROOT[2] else ""))
        self.controls = check_controls(scene.get("controls", {}))
        self.reserve = check_reserve(scene.get("reserve", []))
        self.opacity = num(scene.get("opacity", 1), 0, 1, "opacity")
        require(isinstance(scene.get("reducedMotion", False), bool), "reducedMotion must be true or false")
        revision = scene.get("revision", {})
        require(isinstance(revision, dict) and len(str(revision)) <= 2000, "revision must be a small object")
        self.quiet = int(bool(project.get("reducedMotion")) or scene.get("reducedMotion", False))
        self.values = {k: (c["value"] if c["type"] == "number" else c["options"].index(c["value"]))
                       for k, c in self.controls.items() if c["type"] != "color"}
        self.edge = scene.get("edge", "bottom")
        if isinstance(self.edge, str) and self.edge.startswith("@"):
            self.edge = resolve(self.edge, self.controls, "edge")
        require(self.edge in ("top", "bottom"), "edge must be top or bottom")
        self.band = num(scene.get("band", 150), 8, 2000, "band")
        self.chapters, self.duration = project["chapters"], project["duration"]
        self.starts = [ch["start"] for ch in self.chapters] + [self.duration]
        self.font = font_file(font)
        self.face = int(num(face, 0, 255, "face"))
        self.font_hash = hashlib.sha256(self.font.read_bytes()).hexdigest()
        # Version 1 replays keep their original pixels: colour emoji only when asked for, or in version 2.
        self.emoji = emoji_file(emoji_font) if (emoji_font or self.version >= 2) else None
        if self.emoji is not None:
            require(self.emoji.is_file(), f"emoji font not found: {self.emoji}")
        self.emoji_hash = hashlib.sha256(self.emoji.read_bytes()).hexdigest() if self.emoji else None
        layers = scene.get("layers")
        require(isinstance(layers, list) and 1 <= len(layers) <= 64, "expected 1–64 layers")
        self.layers = []
        for j, row in enumerate(layers):
            try:
                self.layers.append(Layer(row, len(self.chapters), self.controls))
            except (ValueError, TypeError) as exc:
                raise ValueError(f"invalid layer {j+1}: {exc}") from None
        require(sum(x.cost for x in self.layers) <= 250000 and
                sum(x.count for x in self.layers) <= 1600 and
                sum(x.count for x in self.layers if x.kind=="text") <= 200 and
                sum(x.vertices for x in self.layers) <= 9000,
                "scene too expensive, reduce repetitions, samples or label count")

    @lru_cache(maxsize=64)
    def typeface(self, pixels):
        return ImageFont.truetype(str(self.font), pixels, index=self.face)

    @lru_cache(maxsize=64)
    def emoji_face(self, pixels):
        """Return (font, scale). Bitmap emoji fonts only load at their strike size."""
        for size, scale in [(pixels, 1)] + [(k, pixels/k) for k in (109, 136, 160, 96, 64)]:
            try:
                return ImageFont.truetype(str(self.emoji), size), scale
            except OSError:
                continue
        raise ValueError(f"cannot load emoji font {self.emoji.name}")

    def run_length(self, text, emoji, pixels):
        if emoji and self.emoji is not None:
            font, scale = self.emoji_face(pixels)
            return font.getlength(text)*scale
        return self.typeface(pixels).getlength(text)

    def frame(self, time, width, height):
        num(time, 0, self.duration, "frame time")
        d, starts = self.duration, self.starts
        k = max(i for i, a in enumerate(starts[:-1]) if a <= time)
        band = min(height, max(1, round(width*self.band/1000)))
        aa = 2 if width*band <= 2400000 else 1
        factor = aa*width/1000
        H = band*1000/width
        base = dict(self.values, t=time, d=d, p=time/d, quiet=self.quiet, W=1000, H=H, k=k, m=len(self.chapters),
                    pi=math.pi, tau=math.tau, elapsed=time-starts[k],
                    q=unit((time-starts[k])/(starts[k+1]-starts[k])))
        canvas = Image.new("RGBA", (aa*width, aa*band))
        warnings = []
        for j, layer in enumerate(self.layers):
            ink = Image.new("RGBA", canvas.size)
            draw = BlendDraw(ink) if self.version >= 2 else ImageDraw.Draw(ink)
            try:
                for i in range(layer.count):
                    ci = i if layer.each == "chapter" else k
                    a, b = starts[ci:ci+2]
                    env = dict(base, a=a, b=b, left=a/d, right=b/d, u=unit((time-a)/(b-a)),
                               active=int(k == ci), i=i, count=layer.count,
                               r=i/max(1, layer.count-1))
                    for key, value in layer.bind.items():
                        env[key] = value(env)
                    if layer.params["when"](env):
                        if layer.clip is None:
                            self._paint(draw, layer, env, factor, ci, warnings)
                            continue
                        lo = max(0, round(num(layer.clip[0](env), -3000, 3000, "clip")*factor))
                        hi = min(canvas.width, round(num(layer.clip[1](env), -3000, 3000, "clip")*factor))
                        if hi <= lo:
                            continue
                        mark = Image.new("RGBA", canvas.size)
                        self._paint(BlendDraw(mark) if self.version >= 2 else ImageDraw.Draw(mark),
                                    layer, env, factor, ci, warnings)
                        ink.alpha_composite(mark.crop((lo, 0, hi, mark.height)), dest=(lo, 0))
            except (ValueError, ArithmeticError, OverflowError, OSError) as exc:
                raise ValueError(f"layer {j+1} at {time:.6f}s: {exc}") from None
            canvas.alpha_composite(ink)
        if aa != 1:
            # Exact area average of each aa x aa block, on premultiplied colour. Lanczos rang:
            # every hard edge overshot (0.82 alpha became 0.96 at the rim) and left a faint echo
            # two pixels outside, so a "clear" region next to a drawn edge was never quite clear.
            canvas = canvas.convert("RGBa").reduce(aa).convert("RGBA")
        if self.opacity < 1:
            canvas.putalpha(canvas.getchannel("A").point(lambda v: round(v*self.opacity)))
        out = Image.new("RGBA", (width, height))
        out.paste(canvas, (0, height-band if self.edge=="bottom" else 0))
        for x, y, w, h in self.reserve:
            box = (math.floor(x*width), math.floor(y*height), math.ceil((x+w)*width), math.ceil((y+h)*height))
            out.paste((0, 0, 0, 0), box)
        return out, k, sorted(set(warnings))

    def _paint(self, draw, layer, env, factor, ci, warnings):
        def v(key):
            return layer.params[key](env)
        def px(n):
            return round(num(n, -3000, 3000, "coordinate")*factor)
        def xy():
            return px(v("x")), px(v("y"))
        alpha = round(255*unit(v("opacity")))
        if not alpha:
            return
        fill = (*layer.colors[env["i"] % len(layer.colors)], alpha)
        kind = layer.kind
        if kind in ("box", "ellipse"):
            x, y = xy()
            w, h = px(v("w")), px(v("h"))
            if min(w, h) < 1:
                return
            end = (x, y, x+w-1, y+h-1)
            if kind == "box":
                draw.rounded_rectangle(end, max(0, min(w//2, h//2, px(v("radius")))), fill=fill)
            else:
                draw.ellipse(end, fill=fill)
        elif kind in ("polygon", "line", "curve"):
            points = []
            if kind == "curve":
                for j in range(layer.samples):
                    env["s"] = j/(layer.samples-1)
                    points.append(xy())
            elif kind == "polygon" and isinstance(draw, BlendDraw):
                # version 2: unrounded corners, so a polygon thinner than a pixel keeps its coverage
                exact = lambda n: num(n, -3000, 3000, "coordinate")*factor
                points = [(exact(x(env)), exact(y(env))) for x, y in layer.points]
            else:
                points = [(px(x(env)), px(y(env))) for x, y in layer.points]
            if kind == "polygon":
                draw.polygon(points, fill=fill)
            else:
                weight = max(1, px(num(v("weight"), 0, 60, "line weight")))
                draw.line(points, fill=fill, width=weight, joint="curve")
        else:
            chapter = self.chapters[ci]
            value = layer.literal
            if value is None and layer.field == "fit":
                # The first of bar, title, short, emoji and number (or the layer's order) that fits maxWidth;
                # none is not an error.
                value = self._fit(chapter, ci, v, px, layer.order)
                if not value:
                    return
            if value is None:
                if chapter.get("literal") and layer.field in ("label","han","kanji","emoji","short"):
                    warnings.append(f"chapter {ci+1} protected literal title, compact field replaced with index")
                    value = f"{ci+1:02d}"
                elif layer.field == "label":
                    value = chapter.get("short") or chapter["title"]
                elif layer.field == "number":
                    value = f"{ci+1:02d}"
                elif layer.field == "percent":
                    value = f"{math.floor(env['p']*100)}%"
                else:
                    value = chapter.get(layer.field)
            if not value:
                warnings.append(f"chapter {ci+1} has no {layer.field}")
                return
            value = " ".join(value.split())
            x, y = xy()
            size = max(1, px(num(v("size"), 1, 100, "font size")))
            if size > 512:
                raise ValueError("font size exceeds 512 raster pixels")
            font = self.typeface(size)
            mixed = self.emoji is not None and any(e for _, e in runs(value))
            measure = Measure(self, size) if mixed else font
            limit = px(v("maxWidth"))
            if len(value) > 80 or measure.getlength(value) > limit:
                warnings.append(f"chapter {ci+1} {layer.field} exceeds text width")
                value = fit_label(value, measure, limit)
                if not value:
                    warnings.append(f"chapter {ci+1} {layer.field} omitted, use a shorter label")
                    return
            if mixed:
                return self._paint_runs(draw, value, xy(), size, layer.align, fill, env, ci, layer, warnings, px)
            anchor = {"center":"mm","left":"lm","right":"rm"}[layer.align]
            x0, y0, x1, y1 = draw.textbbox((x,y), value, font=font, anchor=anchor)
            if min(x0,y0) < 0 or x1 > px(1000) or y1 > px(env["H"]):
                warnings.append(f"chapter {ci+1} text crosses band edge")
            draw.text((x, y), value, font=font, anchor=anchor, fill=fill)

    def _fit(self, chapter, ci, v, px, order=FIT_ORDER):
        size = max(1, px(num(v("size"), 1, 100, "font size")))
        if size > 512:
            raise ValueError("font size exceeds 512 raster pixels")
        limit = px(v("maxWidth"))
        literal = chapter.get("literal")
        pick = {"title": chapter.get("title"), "number": f"{ci+1:02d}", "bar": chapter.get("bar"),
                "short": None if literal else chapter.get("short"), "emoji": None if literal else chapter.get("emoji")}
        for text in [pick[o] for o in order]:
            text = " ".join((text or "").split())
            if not text or len(text) > 80:
                continue
            mixed = self.emoji is not None and any(e for _, e in runs(text))
            measure = Measure(self, size) if mixed else self.typeface(size)
            if measure.getlength(text) <= limit:
                return text
        return ""

    def _paint_runs(self, draw, value, at, size, align, fill, env, ci, layer, warnings, px):
        """Draw text and colour emoji runs side by side on one vertical centre line."""
        parts = [(part, e, self.run_length(part, e, size)) for part, e in runs(value)]
        total = sum(w for _, _, w in parts)
        x, y = at
        x -= {"left": 0, "center": total/2, "right": total}[align]
        ink = draw.image if isinstance(draw, BlendDraw) else draw._image
        boxes = []
        for part, emoji, width in parts:
            if emoji:
                font, scale = self.emoji_face(size)
                x0, y0, x1, y1 = font.getbbox(part, anchor="lm")
                tile = Image.new("RGBA", (max(1, x1-x0), max(1, y1-y0)))
                ImageDraw.Draw(tile).text((-x0, -y0), part, font=font, anchor="lm", embedded_color=True)
                if scale != 1:
                    tile = tile.resize((max(1, round(tile.width*scale)), max(1, round(tile.height*scale))),
                                       Image.Resampling.LANCZOS)
                    x0, y0 = x0*scale, y0*scale
                if fill[3] < 255:
                    tile.putalpha(tile.getchannel("A").point(lambda a: a*fill[3]//255))
                dest = (round(x+x0), round(y+y0))
                ink.alpha_composite(tile, (max(0, dest[0]), max(0, dest[1])),
                                    (max(0, -dest[0]), max(0, -dest[1])))
                boxes.append((dest[0], dest[1], dest[0]+tile.width, dest[1]+tile.height))
            else:
                font = self.typeface(size)
                boxes.append(draw.textbbox((round(x), y), part, font=font, anchor="lm"))
                draw.text((round(x), y), part, font=font, anchor="lm", fill=fill)
            x += width
        x0 = min(b[0] for b in boxes); y0 = min(b[1] for b in boxes)
        x1 = max(b[2] for b in boxes); y1 = max(b[3] for b in boxes)
        if min(x0, y0) < 0 or x1 > px(1000) or y1 > px(env["H"]):
            warnings.append(f"chapter {ci+1} text crosses band edge")


# Worker processes for bard.frame_stream. They live here, in an importable module, so a spawned
# process can find them whatever script started the render.
_WORKER = None


def start_worker(args):
    global _WORKER
    _WORKER = Score(*args)


def worker_frame(job):
    t, width, height = job
    return _WORKER.frame(t, width, height)[0].tobytes()
