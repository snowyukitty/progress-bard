/* Progress Bard scene interpreter for the browser.
 *
 * A faithful preview of commission/score.py: the same closed arithmetic, the same
 * names, limits and errors, drawn with Canvas 2D. The Python renderer remains the
 * authority for masters; tests/desk_parity.py measures how closely this agrees.
 * No eval, no Function constructor: formulas are parsed into small closures.
 */
(function (root) {
  "use strict";

  const NAMES = new Set("W H pi tau t d p k m elapsed q a b left right u active i count r quiet".split(" "));
  const FIELDS = new Set(["title", "short", "label", "han", "kanji", "emoji", "number", "percent", "fit", "bar"]);
  // Candidates of field fit; a chapter's bar label (a phrase written for the bar) comes first.
  const FIT_ORDER = ["bar", "title", "short", "emoji", "number"];
  const unit = (x) => Math.max(0, Math.min(1, x));
  const ease = (x) => {
    x = unit(x);
    return x * x * (3 - 2 * x);
  };
  const FUN = {
    sin: [Math.sin, 1], cos: [Math.cos, 1], abs: [Math.abs, 1], floor: [Math.floor, 1], ceil: [Math.ceil, 1],
    sqrt: [(x) => { if (x < 0) throw new Error("math domain error"); return Math.sqrt(x); }, 1],
    min: [Math.min, 2], max: [Math.max, 2], clip: [unit, 1], ease: [ease, 1],
    mix: [(a, b, t) => a + (b - a) * t, 3], atan2: [Math.atan2, 2],
  };
  const fail = (message) => { throw new Error(message); };
  const require = (test, message) => { if (!test) fail(message); };
  const isNum = (v) => typeof v === "number" && Number.isFinite(v);
  const num = (v, lo, hi, name) => {
    require(isNum(v) && lo <= v && v <= hi, `${name} must be between ${lo} and ${hi}`);
    return v;
  };
  const bounded = (x) => {
    if (!(x >= -1e8 && x <= 1e8)) fail("expression magnitude above 1e8 or non-finite");
    return x;
  };
  const pymod = (a, b) => {
    if (b === 0) fail("float modulo");
    let r = a % b;
    if (r !== 0 && (r < 0) !== (b < 0)) r += b;
    return r;
  };
  const BIN = {
    "+": (a, b) => a + b, "-": (a, b) => a - b, "*": (a, b) => a * b,
    "/": (a, b) => { if (b === 0) fail("float division by zero"); return a / b; },
    "%": pymod,
    "<": (a, b) => +(a < b), ">": (a, b) => +(a > b), "<=": (a, b) => +(a <= b),
    ">=": (a, b) => +(a >= b), "==": (a, b) => +(a === b), "!=": (a, b) => +(a !== b),
  };
  const COMPARE = new Set(["<", ">", "<=", ">=", "==", "!="]);

  // ------------------------------------------------------------ formulas --
  function tokenize(src) {
    const out = [];
    const re = /\s*(?:(\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?)|([A-Za-z_][A-Za-z0-9_]*)|(<=|>=|==|!=|[-+*/%<>(),]))/y;
    let at = 0;
    src = src.trim();
    while (at < src.length) {
      re.lastIndex = at;
      const m = re.exec(src);
      if (!m) fail("invalid arithmetic expression: " + src);
      at = re.lastIndex;
      if (m[1] !== undefined) out.push({ kind: "num", value: parseFloat(m[1]) });
      else if (m[2] !== undefined) out.push({ kind: "name", value: m[2] });
      else out.push({ kind: "op", value: m[3] });
    }
    return out;
  }

  /** Compile one formula. Returns [fn(env), cost] with cost counted like Python's ast.walk. */
  function formula(value, names) {
    if (typeof value === "number") {
      const c = num(value, -1e8, 1e8, "constant");
      return [() => c, 1];
    }
    require(typeof value === "string" && value.length > 0 && value.length <= 256 &&
      /^[a-zA-Z0-9_.,() +*/%<>=!-]+$/.test(value), `invalid expression ${String(value).slice(0, 60)}`);
    const tokens = tokenize(value);
    let pos = 0, cost = 0;
    const peek = () => tokens[pos];
    const take = () => tokens[pos++];
    const isOp = (tok, ...ops) => tok && tok.kind === "op" && ops.includes(tok.value);
    function compare() {
      let left = additive();
      if (isOp(peek(), ...COMPARE)) {
        const op = take().value;
        const right = additive();
        if (isOp(peek(), ...COMPARE)) fail("comparisons must have two operands");
        cost += 2;
        const fn = BIN[op], l = left;
        left = (env) => bounded(fn(l(env), right(env)));
      }
      return left;
    }
    function additive() {
      let left = term();
      while (isOp(peek(), "+", "-")) {
        const fn = BIN[take().value], l = left, r = term();
        cost += 2;
        left = (env) => bounded(fn(l(env), r(env)));
      }
      return left;
    }
    function term() {
      let left = unary();
      while (isOp(peek(), "*", "/", "%")) {
        const fn = BIN[take().value], l = left, r = unary();
        cost += 2;
        left = (env) => bounded(fn(l(env), r(env)));
      }
      return left;
    }
    function unary() {
      if (isOp(peek(), "+", "-")) {
        const sign = take().value === "-" ? -1 : 1;
        const x = unary();
        cost += 2;
        return (env) => sign * x(env);
      }
      return atom();
    }
    function atom() {
      const tok = take();
      if (!tok) fail("invalid arithmetic expression: " + value);
      if (tok.kind === "num") {
        cost += 1;
        const c = num(tok.value, -1e8, 1e8, "constant");
        return () => c;
      }
      if (tok.kind === "name") {
        if (isOp(peek(), "(")) {
          take();
          const spec = FUN[tok.value];
          if (!spec) fail("unknown name or forbidden operation in " + value);
          const args = [];
          if (!isOp(peek(), ")")) {
            args.push(compare());
            while (isOp(peek(), ",")) {
              take();
              args.push(compare());
            }
          }
          require(isOp(take(), ")"), "invalid arithmetic expression: " + value);
          require(args.length === spec[1], "incorrect function arguments");
          cost += 3;
          const fn = spec[0];
          return (env) => bounded(fn(...args.map((a) => a(env))));
        }
        if (!names.has(tok.value)) fail("unknown name or forbidden operation in " + value);
        cost += 2;
        const key = tok.value;
        return (env) => env[key];
      }
      if (isOp(tok, "(")) {
        const inner = compare();
        require(isOp(take(), ")"), "invalid arithmetic expression: " + value);
        return inner;
      }
      fail("invalid arithmetic expression: " + value);
    }
    const fn = compare();
    require(pos === tokens.length, "invalid arithmetic expression: " + value);
    require(cost <= 88, `${cost} syntax nodes, the limit is 88: move parts into let variables` +
      (names.has("s") ? " (s cannot be used in let: split the curve into simpler curves instead)" : ""));
    return [fn, cost];
  }

  function within(where, build) {
    try {
      return build();
    } catch (e) {
      throw new Error(`${where}: ${e.message}`);
    }
  }

  function variables(bindings, names) {
    require(bindings && typeof bindings === "object" && !Array.isArray(bindings) &&
      Object.keys(bindings).length <= 24, "let accepts at most 24 names");
    const compiled = {};
    let cost = 0;
    for (const [name, expr] of Object.entries(bindings)) {
      require(/^[a-z][a-zA-Z0-9_]{0,23}$/.test(name) && !names.has(name) && !(name in FUN) && name !== "s",
        "invalid or reserved name " + name);
      const [fn, c] = within(`let.${name}`, () => formula(expr, names));
      compiled[name] = fn;
      names.add(name);
      cost += c;
    }
    return [compiled, cost];
  }

  // ---------------------------------------------------- scene validation --
  function checkProject(project) {
    require(project && typeof project === "object", "invalid project");
    const duration = num(project.duration, 0.001, 86400, "duration");
    const chapters = project.chapters;
    require(Array.isArray(chapters) && chapters.length >= 1 && chapters.length <= 500, "expected 1–500 chapters");
    let last = -1;
    chapters.forEach((ch, j) => {
      const start = num(ch.start, 0, duration, `chapter ${j + 1} start`);
      require(start < duration && ((j === 0 && start === 0) || (j > 0 && start > last)),
        `chapter ${j + 1} must follow the previous chapter and start before the end, with chapter 1 at 0`);
      last = start;
      require(typeof ch.title === "string" && ch.title.trim(), `chapter ${j + 1} needs a nonempty title`);
      for (const key of ["short", "han", "kanji", "emoji", "bar"])
        require(ch[key] === undefined || (typeof ch[key] === "string" && ch[key].length <= 256),
          `chapter ${j + 1} needs string labels up to 256 characters`);
    });
    return project;
  }

  function resolve(ref, controls, use) {
    const c = controls[ref.slice(1)];
    require(c, `unknown control ${ref}`);
    const want = { color: ["color"], field: ["choice"], edge: ["choice"] }[use];
    require(want.includes(c.type), `control ${ref} cannot supply a ${use}`);
    if (use === "field") require(c.options.every((o) => FIELDS.has(o)), `every option of ${ref} must be a text field`);
    if (use === "edge") require(c.options.every((o) => o === "top" || o === "bottom"), `options of ${ref} must be top or bottom`);
    return c.value;
  }

  function checkControls(raw) {
    require(raw && typeof raw === "object" && !Array.isArray(raw) && Object.keys(raw).length <= 16,
      "controls accepts at most 16 entries");
    for (const [name, c] of Object.entries(raw)) {
      require(/^[a-z][a-zA-Z0-9_]{0,23}$/.test(name) && !NAMES.has(name) && !(name in FUN) && name !== "s",
        `invalid or reserved control name ${name}`);
      require(c && ["number", "choice", "color"].includes(c.type), `control ${name} needs type number, choice or color`);
      if (c.type === "number") {
        num(c.min, -1e6, 1e6, `control ${name} min`);
        num(c.max, -1e6, 1e6, `control ${name} max`);
        require(c.min < c.max, `control ${name} needs min below max`);
        num(c.value, c.min, c.max, `control ${name} value`);
      } else if (c.type === "choice") {
        require(Array.isArray(c.options) && c.options.length >= 2 && c.options.length <= 8 && c.options.includes(c.value),
          `control ${name} value must be one of its options`);
      } else {
        require(/^#[a-fA-F0-9]{6}$/.test(c.value), `control ${name} value must be #RRGGBB`);
      }
    }
    return raw;
  }

  const KEYS = {
    box: ["x", "y", "w", "h", "radius"], ellipse: ["x", "y", "w", "h"], line: ["points", "weight"],
    polygon: ["points"], curve: ["x", "y", "weight", "samples"],
    text: ["x", "y", "field", "literal", "align", "size", "maxWidth", "order"],
  };
  const DEFAULTS = { when: 1, opacity: 1, weight: 1, radius: 0, maxWidth: 1000 };

  function compileLayer(raw, n, controls) {
    require(raw && typeof raw === "object", "layer must be a JSON object");
    const kind = raw.draw;
    require(kind in KEYS, "unknown draw command");
    const L = { kind, each: raw.each === undefined ? 1 : raw.each };
    L.count = L.each === "chapter" ? n : L.each;
    require(Number.isInteger(L.count) && L.count >= 1 && L.count <= 500, "each must be chapter or 1–500");
    const names = new Set(NAMES);
    for (const [k, c] of Object.entries(controls)) if (c.type !== "color") names.add(k);
    let work;
    [L.bind, work] = variables(raw.let || {}, names);
    const allowed = new Set(["draw", "each", "let", "when", "color", "opacity", "clipLeft", "clipRight", ...KEYS[kind]]);
    const bad = Object.keys(raw).filter((k) => !allowed.has(k)).sort();
    require(!bad.length, `unknown ${kind} keys ${JSON.stringify(bad)}`);
    let colors = raw.color === undefined ? "#ffffff" : raw.color;
    if (typeof colors === "string") colors = [colors];
    require(Array.isArray(colors) && colors.length >= 1 && colors.length <= 500, "expected #RRGGBB colors");
    colors = colors.map((c) => (typeof c === "string" && c.startsWith("@") ? resolve(c, controls, "color") : c));
    require(colors.every((c) => typeof c === "string" && /^#[a-fA-F0-9]{6}$/.test(c)), "expected #RRGGBB colors");
    L.colors = colors.map((c) => [1, 3, 5].map((j) => parseInt(c.slice(j, j + 2), 16)));
    L.samples = raw.samples === undefined ? 60 : raw.samples;
    require(Number.isInteger(L.samples) && L.samples >= 2 && L.samples <= 512, "curve samples must be 2–512");
    L.params = {};
    const scalar = KEYS[kind].filter((k) => !["field", "literal", "align", "points", "samples", "order"].includes(k));
    for (const key of [...scalar, "when", "opacity"].sort()) {
      const sampled = kind === "curve" && (key === "x" || key === "y");
      require(key in raw || key in DEFAULTS, `missing ${kind}.${key}`);
      const scope = sampled ? new Set([...names, "s"]) : names;
      const [fn, c] = within(`${kind}.${key}`, () => formula(key in raw ? raw[key] : DEFAULTS[key], scope));
      L.params[key] = fn;
      work += c * (sampled ? L.samples : 1);
    }
    // Optional horizontal clip, in the same units as x: each mark is drawn only between the two.
    L.clip = null;
    if ("clipLeft" in raw || "clipRight" in raw) {
      L.clip = [["clipLeft", 0], ["clipRight", 1000]].map(([key, dflt]) => {
        const [fn, c] = within(`${kind}.${key}`, () => formula(key in raw ? raw[key] : dflt, names));
        work += c;
        return fn;
      });
    }
    L.points = [];
    if (kind === "polygon" || kind === "line") {
      const pts = raw.points;
      require(Array.isArray(pts) && pts.length >= (kind === "polygon" ? 3 : 2) && pts.length <= 96,
        "expected [x,y] pairs, at most 96");
      for (const [n, pair] of pts.entries()) {
        require(Array.isArray(pair) && pair.length === 2, "expected an [x,y] pair");
        const [[x, cx], [y, cy]] = within(`points[${n}]`, () => [formula(pair[0], names), formula(pair[1], names)]);
        work += cx + cy;
        L.points.push([x, y]);
      }
    }
    if (kind === "text") {
      L.field = raw.field === undefined ? "label" : raw.field;
      if (typeof L.field === "string" && L.field.startsWith("@")) L.field = resolve(L.field, controls, "field");
      L.align = raw.align === undefined ? "center" : raw.align;
      L.literal = raw.literal;
      require(FIELDS.has(L.field) && ["left", "center", "right"].includes(L.align), "invalid label field or alignment");
      require(!("literal" in raw) || (!("field" in raw) && typeof L.literal === "string" &&
        L.literal.length >= 1 && L.literal.length <= 80), "choose literal text up to 80 characters or a field");
      // Which candidates field "fit" may try, in this order (default: all four).
      L.order = raw.order === undefined ? [...FIT_ORDER] : raw.order;
      require(!("order" in raw) || L.field === "fit", "order applies only to field fit");
      require(Array.isArray(L.order) && L.order.length >= 1 && L.order.length <= 5 &&
        new Set(L.order).size === L.order.length && L.order.every((o) => FIT_ORDER.includes(o)),
        "order lists bar, title, short, emoji or number");
    }
    const vertices = kind === "curve" ? L.samples : L.points.length;
    L.cost = work * L.count;
    L.vertices = vertices * L.count;
    return L;
  }

  const segmenter = typeof Intl !== "undefined" && Intl.Segmenter ? new Intl.Segmenter(undefined, { granularity: "grapheme" }) : null;
  const graphemes = (s) => (segmenter ? Array.from(segmenter.segment(s), (x) => x.segment) : Array.from(s));

  function fitLabel(text, measure, budget) {
    const parts = graphemes(text);
    let lo = 0, hi = Math.min(80, parts.length);
    while (lo < hi) {
      const mid = (lo + hi + 1) >> 1;
      const cand = parts.slice(0, mid).join("");
      if (cand.length <= 80 && measure(cand + "…") <= budget) lo = mid;
      else hi = mid - 1;
    }
    return lo ? parts.slice(0, lo).join("") + "…" : "";
  }

  const ROOT = {
    1: new Set(["version", "name", "edge", "band", "layers", "note"]),
  };
  ROOT[2] = new Set([...ROOT[1], "controls", "reserve", "opacity", "reducedMotion", "revision"]);

  /** Compile a scene against a project. Throws on any error the Python host would reject. */
  function compile(project, scene, options = {}) {
    checkProject(project);
    require(scene && ROOT[scene.version], "expected a version 1 or 2 scene");
    const extra = Object.keys(scene).filter((k) => !ROOT[scene.version].has(k)).sort();
    require(!extra.length, `unknown scene keys ${JSON.stringify(extra)}`);
    const controls = checkControls(scene.controls || {});
    const reserve = scene.reserve || [];
    require(Array.isArray(reserve) && reserve.length <= 8, "reserve accepts at most 8 regions");
    reserve.forEach((r, j) => {
      for (const k of "xywh") num(r[k], 0, 1, `reserve ${j + 1} ${k}`);
      require(r.w > 0 && r.h > 0 && r.x + r.w <= 1 + 1e-9 && r.y + r.h <= 1 + 1e-9, `reserve ${j + 1} must lie inside the frame`);
    });
    const opacity = num(scene.opacity === undefined ? 1 : scene.opacity, 0, 1, "opacity");
    let edge = scene.edge === undefined ? "bottom" : scene.edge;
    if (typeof edge === "string" && edge.startsWith("@")) edge = resolve(edge, controls, "edge");
    require(edge === "top" || edge === "bottom", "edge must be top or bottom");
    const band = num(scene.band === undefined ? 150 : scene.band, 8, 2000, "band");
    const layers = scene.layers;
    require(Array.isArray(layers) && layers.length >= 1 && layers.length <= 64, "expected 1–64 layers");
    const compiled = layers.map((row, j) => {
      try {
        return compileLayer(row, project.chapters.length, controls);
      } catch (e) {
        fail(`invalid layer ${j + 1}: ${e.message}`);
      }
    });
    const sum = (f) => compiled.reduce((a, l) => a + f(l), 0);
    require(sum((l) => l.cost) <= 250000 && sum((l) => l.count) <= 1600 &&
      sum((l) => (l.kind === "text" ? l.count : 0)) <= 200 && sum((l) => l.vertices) <= 9000,
      "scene too expensive, reduce repetitions, samples or label count");
    const values = {};
    for (const [k, c] of Object.entries(controls)) {
      if (c.type === "number") values[k] = c.value;
      else if (c.type === "choice") values[k] = c.options.indexOf(c.value);
    }
    return {
      project, scene, edge, band, opacity, reserve, layers: compiled, values,
      quiet: +(!!project.reducedMotion || !!scene.reducedMotion),
      chapters: project.chapters, duration: project.duration,
      starts: [...project.chapters.map((c) => c.start), project.duration],
      family: options.family || "sans-serif",
    };
  }

  // -------------------------------------------------------------- render --
  // Scratch surfaces are kept per size, so callers drawing at several sizes do not reallocate them.
  const scratch = new Map();
  function surface(key, w, h) {
    key = `${key}:${w}x${h}`;
    if (!scratch.has(key) && scratch.size > 16) scratch.clear();
    let c = scratch.get(key);
    if (!c) {
      c = typeof document !== "undefined" ? document.createElement("canvas") : new OffscreenCanvas(w, h);
      scratch.set(key, c);
    }
    if (c.width !== w || c.height !== h) {
      c.width = w;
      c.height = h;
    }
    return c;
  }

  /** Draw the overlay for one time into ctx, sized width x height. Returns {k, warnings}.
      `view` ({x, w}, in the same pixels, optional) draws only the columns x..x+w of that overlay, at
      their place in ctx: the result in those columns is the same as a full render, at a fraction of
      the cost when the window is narrow (a close-up of a large overlay). */
  function render(S, ctx, time, width, height, view) {
    num(time, 0, S.duration, "frame time");
    const { starts, duration: d } = S;
    let k = 0;
    for (let i = 0; i < starts.length - 1; i++) if (starts[i] <= time) k = i;
    const band = Math.min(height, Math.max(1, Math.round((width * S.band) / 1000)));
    const factor = width / 1000;
    const H = (band * 1000) / width;
    const base = Object.assign({}, S.values, {
      t: time, d, p: time / d, quiet: S.quiet, W: 1000, H, k, m: S.chapters.length,
      pi: Math.PI, tau: 2 * Math.PI, elapsed: time - starts[k],
      q: unit((time - starts[k]) / (starts[k + 1] - starts[k])),
    });
    const vx = view ? Math.max(0, Math.floor(view.x)) : 0;
    const vw = view ? Math.max(1, Math.min(width - vx, Math.ceil(view.w))) : width;
    const bandCanvas = surface("band", vw, band);
    const bctx = bandCanvas.getContext("2d");
    bctx.clearRect(0, 0, vw, band);
    const layerCanvas = surface("layer", vw, band);
    const lctx = layerCanvas.getContext("2d");
    const warnings = new Set();
    S.layers.forEach((L, j) => {
      lctx.setTransform(1, 0, 0, 1, 0, 0);
      lctx.clearRect(0, 0, vw, band);
      lctx.setTransform(1, 0, 0, 1, -vx, 0);
      try {
        for (let i = 0; i < L.count; i++) {
          const ci = L.each === "chapter" ? i : k;
          const a = starts[ci], b = starts[ci + 1];
          const env = Object.assign({}, base, {
            a, b, left: a / d, right: b / d, u: unit((time - a) / (b - a)),
            active: +(k === ci), i, count: L.count, r: i / Math.max(1, L.count - 1),
          });
          for (const [key, fn] of Object.entries(L.bind)) env[key] = fn(env);
          if (!L.params.when(env)) continue;
          if (!L.clip) { paint(S, lctx, L, env, factor, ci, warnings); continue; }
          const lo = Math.max(0, Math.round(num(L.clip[0](env), -3000, 3000, "clip") * factor));
          const hi = Math.min(width, Math.round(num(L.clip[1](env), -3000, 3000, "clip") * factor));
          if (hi <= lo) continue;
          lctx.save();
          lctx.beginPath();
          lctx.rect(lo, 0, hi - lo, band);
          lctx.clip();
          paint(S, lctx, L, env, factor, ci, warnings);
          lctx.restore();
        }
      } catch (e) {
        fail(`layer ${j + 1} at ${time.toFixed(6)}s: ${e.message}`);
      }
      bctx.drawImage(layerCanvas, 0, 0);
    });
    ctx.save();
    ctx.globalAlpha = S.opacity;
    ctx.drawImage(bandCanvas, vx, S.edge === "bottom" ? height - band : 0);
    ctx.restore();
    for (const r of S.reserve) {
      const x0 = Math.floor(r.x * width), y0 = Math.floor(r.y * height);
      ctx.clearRect(x0, y0, Math.ceil((r.x + r.w) * width) - x0, Math.ceil((r.y + r.h) * height) - y0);
    }
    return { k, warnings: [...warnings].sort(), band };
  }

  function paint(S, ctx, L, env, factor, ci, warnings) {
    const v = (key) => L.params[key](env);
    const px = (n) => num(n, -3000, 3000, "coordinate") * factor;
    const alpha = Math.round(255 * unit(v("opacity")));
    if (!alpha) return;
    const [r, g, b] = L.colors[env.i % L.colors.length];
    const fill = `rgba(${r},${g},${b},${alpha / 255})`;
    ctx.fillStyle = fill;
    ctx.strokeStyle = fill;
    if (L.kind === "box" || L.kind === "ellipse") {
      const x = px(v("x")), y = px(v("y")), w = px(v("w")), h = px(v("h"));
      if (Math.min(w, h) < 0.5) return;
      ctx.beginPath();
      if (L.kind === "box") {
        const rad = Math.max(0, Math.min(w / 2, h / 2, px(v("radius"))));
        if (rad > 0 && ctx.roundRect) ctx.roundRect(x, y, w, h, rad);
        else ctx.rect(x, y, w, h);
      } else {
        ctx.ellipse(x + w / 2, y + h / 2, w / 2, h / 2, 0, 0, 2 * Math.PI);
      }
      ctx.fill();
    } else if (L.kind === "polygon" || L.kind === "line" || L.kind === "curve") {
      const pts = [];
      if (L.kind === "curve") {
        for (let j = 0; j < L.samples; j++) {
          env.s = j / (L.samples - 1);
          pts.push([px(v("x")), px(v("y"))]);
        }
      } else {
        for (const [x, y] of L.points) pts.push([px(x(env)), px(y(env))]);
      }
      ctx.beginPath();
      pts.forEach(([x, y], j) => (j ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
      if (L.kind === "polygon") {
        ctx.closePath();
        ctx.fill();
      } else {
        ctx.lineWidth = Math.max(0.5, num(v("weight"), 0, 60, "line weight") * factor);
        ctx.lineCap = "butt";
        ctx.lineJoin = "round";
        ctx.stroke();
      }
    } else {
      const chapter = S.chapters[ci];
      let value = L.literal;
      if (value === undefined && L.field === "fit") {
        // The first of bar, title, short, emoji and number (or the layer's order) that fits maxWidth; none is not an error.
        const fsize = Math.max(1, px(num(v("size"), 1, 100, "font size")));
        ctx.font = `${fsize}px ${S.family}, "Segoe UI Emoji", "Apple Color Emoji", "Noto Color Emoji", sans-serif`;
        const flimit = px(v("maxWidth"));
        const pick = { title: chapter.title, number: String(ci + 1).padStart(2, "0"), bar: chapter.bar,
          short: chapter.literal ? undefined : chapter.short, emoji: chapter.literal ? undefined : chapter.emoji };
        value = "";
        for (let text of L.order.map((o) => pick[o])) {
          text = (text || "").split(/\s+/).filter(Boolean).join(" ");
          if (text && text.length <= 80 && ctx.measureText(text).width <= flimit) { value = text; break; }
        }
        if (!value) return;
      }
      if (value === undefined) {
        if (chapter.literal && ["label", "han", "kanji", "emoji", "short"].includes(L.field)) {
          warnings.add(`chapter ${ci + 1} protected literal title, compact field replaced with index`);
          value = String(ci + 1).padStart(2, "0");
        } else if (L.field === "label") value = chapter.short || chapter.title;
        else if (L.field === "number") value = String(ci + 1).padStart(2, "0");
        else if (L.field === "percent") value = `${Math.floor(env.p * 100)}%`;
        else value = chapter[L.field];
      }
      if (!value) {
        warnings.add(`chapter ${ci + 1} has no ${L.field}`);
        return;
      }
      value = value.split(/\s+/).filter(Boolean).join(" ");
      const x = px(v("x")), y = px(v("y"));
      const size = Math.max(1, px(num(v("size"), 1, 100, "font size")));
      ctx.font = `${size}px ${S.family}, "Segoe UI Emoji", "Apple Color Emoji", "Noto Color Emoji", sans-serif`;
      const measure = (s) => ctx.measureText(s).width;
      const limit = px(v("maxWidth"));
      if (value.length > 80 || measure(value) > limit) {
        warnings.add(`chapter ${ci + 1} ${L.field} exceeds text width`);
        value = fitLabel(value, measure, limit);
        if (!value) {
          warnings.add(`chapter ${ci + 1} ${L.field} omitted, use a shorter label`);
          return;
        }
      }
      ctx.textAlign = L.align;
      ctx.textBaseline = "alphabetic";
      const m = ctx.measureText(value);
      // Pillow's "m" anchor centres between the font's ascender and descender.
      const asc = m.fontBoundingBoxAscent ?? size * 0.8, desc = m.fontBoundingBoxDescent ?? size * 0.2;
      const baseline = y + (asc - desc) / 2;
      const left = x - (L.align === "center" ? m.width / 2 : L.align === "right" ? m.width : 0);
      if (left < 0 || baseline - m.actualBoundingBoxAscent < 0 || left + m.width > px(1000) ||
        baseline + m.actualBoundingBoxDescent > px(env.H)) warnings.add(`chapter ${ci + 1} text crosses band edge`);
      ctx.fillText(value, x, baseline);
    }
  }

  const api = { compile, render, formula, graphemes, fitLabel, NAMES, FIELDS };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.BardScene = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
