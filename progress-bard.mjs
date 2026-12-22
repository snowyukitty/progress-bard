let ProgressBard;
/* Progress Bard — deterministic Canvas2D overlay engine. All time values in seconds. */
(function () {
  "use strict";
  const palettes = {
    coast: ["#ff856f", "#ffce73", "#8ae1c6", "#8ebaff", "#c9a1fa", "#ff9dbc"],
    tea: ["#afcdb4", "#f1d9a4", "#e9a884", "#c0b4a9", "#90afa3", "#dbd5a9"],
    ink: ["#fff7df", "#e1d9c4", "#f1e9dd", "#cecac5", "#ebe3d0", "#fff9f0"],
    pop: ["#FF5C77", "#CF8DFF", "#87C1FF", "#4EE7B7", "#F8ED5E", "#FF9959"],
    dusk: ["#F5A1AC", "#c893d4", "#a2a9f4", "#8CBDE9", "#8FCDCC", "#F6BC95"],
    navy: ["#4381EC", "#2762C9", "#448BA8", "#2C7997", "#5260B8", "#526E94"],
    signal: ["#DDF875", "#DDF875", "#DDF875", "#DDF875", "#DDF875", "#DDF875"],
  };
  const styles = {
    folio: "Folio",
    tide: "Tide",
    signal: "Signal",
    blocks: "Chroma",
    capsule: "Capsules",
    arrow: "Relay",
    rail: "Stations",
    cat: "Pixel cat",
    paper: "Scraps",
    news: "Bulletin",
    ticks: "Meter",
    line: "Fine line",
    ring: "Dial",
  };
  const demo = {
    version: 2,
    compact: "auto",
    language: "mixed",
    reducedMotion: false,
    duration: 24,
    chapters: ["Prologue", "Coastline", "Chasing dusk", "Empty station", "Old town", "Homeward"].map(
      (title, i) => ({ title, id: "coast-" + (i + 1), start: [0, 3, 7, 12, 17, 21][i] }),
    ),
    type: "blocks",
    position: "bottom",
    palette: "coast",
    size: 100,
    margin: 4,
    edge: 5,
    opacity: 100,
    shade: 78,
    font: "sans",
    layout: "time",
    marker: true,
    labels: "auto",
  };
  const clamp = (x, a, b) => Math.max(a, Math.min(b, x)),
    pad = (n) => String(n).padStart(2, "0");
  function timecode(t, ms = false) {
    const v = Math.round(t * (ms ? 1000 : 1)),
      s = ms ? Math.floor(v / 1000) : v;
    return (
      (s >= 3600 ? pad(Math.floor(s / 3600)) + ":" : "") +
      pad(Math.floor(s / 60) % 60) +
      ":" +
      pad(s % 60) +
      (ms && v % 1000 ? ("." + String(v % 1000).padStart(3, "0")).replace(/0+$/, "") : "")
    );
  }
  function seconds(v) {
    const s = String(v).trim().replaceAll("：", ":").replace(",", ".");
    if (!/^\d+(?::\d{1,2}){0,2}(?:\.\d+)?$/.test(s)) throw Error("Invalid time " + s);
    const n = s.split(":").map(Number);
    if (n.slice(1).some((x) => x >= 60)) throw Error("Minutes or seconds out of range " + s);
    return n.reduce((a, b) => 60 * a + b, 0);
  }
  function validate(chapters, duration) {
    if (!Number.isFinite(duration) || duration <= 0) throw Error("Enter a valid duration.");
    if (!Array.isArray(chapters) || !chapters.length || chapters.length > 500)
      throw Error("Provide 1 to 500 chapters.");
    if (chapters[0].start !== 0) throw Error("The first chapter must start at 00:00.");
    chapters.forEach(({ title, start }, i) => {
      for (const field of ["short", "han", "kanji", "emoji"]) {
        const val = chapters[i][field];
        if (val != null && typeof val !== "string")
          throw Error("Invalid " + field + " for chapter " + (i + 1));
      }
      if (typeof title !== "string" || !title.trim()) throw Error("Chapter " + (i + 1) + " needs a title.");
      if (!Number.isFinite(start) || start >= duration || (i && start <= chapters[i - 1].start))
        throw Error("Chapter " + (i + 1) + " must start after its predecessor and before the end.");
    });
    return chapters;
  }
  function parse(text, duration) {
    const chapters = text
      .trim()
      .split(/\r?\n/)
      .map((x) => x.trim())
      .filter(Boolean)
      .map((line, i) => {
        const m = line.match(/^\[?(\d+(?:[:：]\d{1,2}){0,2}(?:[.,]\d+)?)\]?(?:\s+|\s*[-–—|、,，]\s*)(.+)$/u);
        if (!m) throw Error("Use 00:00 Title on line " + (i + 1) + ".");
        return { start: seconds(m[1]), title: m[2].replace(/^[-–—|]\s*/, "").trim() };
      });
    return validate(chapters, duration);
  }
  function cues(text) {
    let out = [];
    for (const chunk of text
      .replace(/\r/g, "")
      .trim()
      .split(/\n\s*\n/)) {
      const lines = chunk.split("\n"),
        j = lines.findIndex((v) => v.includes("-->"));
      if (j < 0) continue;
      const [a, b] = lines[j].trim().split(/\s*-->\s*/);
      const title = lines
        .slice(j + 1)
        .join(" ")
        .replace(/<[^>]*>/g, "")
        .replace(/\s+/g, " ")
        .trim();
      const start = seconds(a),
        end = seconds(b.split(/\s+/)[0]);
      if (end > start && title) out.push({ start, end, title });
    }
    if (!out.length) throw Error("No valid SRT or VTT cues.");
    return out.sort((a, b) => a.start - b.start);
  }
  // An offline draft. Strong cuts can occur anywhere, including far from an equal-time grid.
  function suggest(rows, duration, count = 6) {
    const data = rows
      .filter((x) => x.start >= 0 && x.start < duration && x.title?.trim())
      .sort((a, b) => a.start - b.start);
    if (!data.length) throw Error("The transcript contains no cues inside this film.");
    const n = Math.min(data.length, clamp(Math.round(count) || 6, 1, 40)),
      step = duration / n;
    const keys = (s) => {
      let a =
        s.toLowerCase().match(/[a-z0-9]+|[\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}]/gu) || [];
      return new Set(a.map((v, i) => (v.length > 1 ? v : v + (a[i + 1] || ""))));
    };
    const marks =
      /^(首先|然後|然后|接下來|接下来|再來|其次|第[一二三四五六七八九十0-9]+[章節节点步個个部]|最後|最后|總結|总结|不過|但是|next\b|finally\b|in conclusion\b|chapter \d|まず|次に|最後に)/i;
    const choices = [];
    for (let i = 1; i < data.length; i++) {
      const a = keys(
          data
            .slice(Math.max(0, i - 4), i)
            .map((x) => x.title)
            .join(" "),
        ),
        b = keys(
          data
            .slice(i, i + 4)
            .map((x) => x.title)
            .join(" "),
        );
      let same = 0;
      for (const v of a) if (b.has(v)) same++;
      const change = 1 - same / Math.max(1, Math.min(a.size, b.size)),
        gap = clamp((data[i].start - data[i - 1].end) / 1.4, 0, 1);
      const t = data[i].start;
      if (t > 0 && t !== data[i - 1].start)
        choices.push({ i, t, score: 1.1 * gap + 1.4 * change + (marks.test(data[i].title) ? 3.2 : 0) });
    }
    // Thin very long inputs within time buckets so the tail always has representation.
    let candidates = choices;
    if (choices.length > 480) {
      const buckets = Array.from({ length: 120 }, () => []);
      for (const c of choices) buckets[Math.min(119, Math.floor((120 * c.t) / duration))].push(c);
      candidates = buckets
        .flatMap((row) => row.sort((a, b) => b.score - a.score).slice(0, 4))
        .sort((a, b) => a.t - b.t);
    }
    const cuts = [{ i: 0, t: 0, score: 0 }, ...candidates, { i: data.length, t: duration, score: 0 }],
      m = cuts.length;
    const prev = Array.from({ length: n + 1 }, () => new Int32Array(m).fill(-1));
    let dp = new Float64Array(m).fill(-Infinity);
    dp[0] = 0;
    const minLength = Math.min(0.45, step * 0.12);
    let best = [];
    for (let k = 1; k <= n; k++) {
      const next = new Float64Array(m).fill(-Infinity);
      for (let r = k; r < m; r++)
        for (let l = k - 1; l < r; l++) {
          if (!Number.isFinite(dp[l])) continue;
          const d = cuts[r].t - cuts[l].t;
          if (d < minLength) continue;
          const v = dp[l] + cuts[r].score - 1.05 * (d / step - 1) ** 2;
          if (v > next[r]) {
            next[r] = v;
            prev[k][r] = l;
          }
        }
      if (Number.isFinite(next[m - 1])) {
        best = [];
        for (let r = m - 1, j = k; j > 0; j--) {
          r = prev[j][r];
          best.unshift(cuts[r].i);
        }
      }
      dp = next;
    }
    if (!best.length) best = [0];
    return validate(
      best.map((i, k) => {
        const raw = data[i].title,
          phrase =
            raw
              .replace(/^(那麼|那么|接下來|接下来|然後|然后|首先|最後|最后)[，,、 ]*/, "")
              .split(/[。！？!?，,]/)[0]
              .trim() || raw;
        const slice = graphemes(phrase),
          title = slice.length > 32 ? slice.slice(0, 31).join("") + "…" : phrase;
        return {
          id: "cue-" + (i + 1),
          start: k ? data[i].start : 0,
          title,
          evidence: raw,
          cueRange: [i + 1, best[k + 1] ?? data.length],
        };
      }),
      duration,
    );
  }
  // Compact marks are independent editorial statements. Never cut a title down to its first Han character.
  const segmenter =
    typeof Intl.Segmenter === "function" ? new Intl.Segmenter(undefined, { granularity: "grapheme" }) : null;
  const graphemes = (s) => (segmenter ? Array.from(segmenter.segment(s), (part) => part.segment) : [s]);
  const lexicon = [
    ["Introduction", "Intro", "序", "序", "📖"],
    ["Prologue", "Start", "序", "序", "🌱"],
    ["Departure", "Depart", "出發", "出発", "🚉"],
    ["Arrival", "Arrive", "抵達", "到着", "📍"],
    ["Station", "Stop", "站", "駅", "🚉"],
    ["Sea", "Sea", "海", "海", "🌊"],
    ["Mountain", "Peak", "山", "山", "⛰️"],
    ["Bridge", "Bridge", "橋", "橋", "🌉"],
    ["Rain", "Rain", "雨", "雨", "☔"],
    ["Wind", "Wind", "風", "風", "🍃"],
    ["Snow", "Snow", "雪", "雪", "❄️"],
    ["Night", "Night", "夜", "夜", "🌙"],
    ["Sunrise", "Dawn", "日出", "日の出", "🌅"],
    ["Sunset", "Dusk", "日落", "夕日", "🌇"],
    ["Question", "Ask", "問", "問", "❓"],
    ["Problem", "Issue", "問題", "課題", "🔎"],
    ["Hypothesis", "Idea", "假設", "仮説", "💡"],
    ["Experiment", "Lab", "實驗", "実験", "🧪"],
    ["Testing", "Test", "測試", "検証", "🔬"],
    ["Results", "Result", "結果", "結果", "📊"],
    ["Comparison", "Compare", "比較", "比較", "⚖️"],
    ["Conclusion", "Close", "結論", "結論", "🏁"],
    ["Summary", "Recap", "摘要", "要約", "📝"],
    ["Cost", "Cost", "費用", "費用", "💰"],
    ["Price", "Price", "價格", "価格", "🏷️"],
    ["Battery life", "Battery", "續航", "電池持ち", "🔋"],
    ["Camera", "Camera", "相機", "カメラ", "📷"],
    ["Performance", "Speed", "效能", "性能", "⚡"],
    ["Safety", "Safety", "安全", "安全", "🛡️"],
    ["Design", "Design", "設計", "設計", "✏️"],
    ["Code", "Code", "程式", "コード", "💻"],
    ["Credits", "Credits", "致謝", "謝辞", "🎬"],
  ];
  const norm = (s) => s.normalize("NFC").toLowerCase().trim();
  const marks = new Map();
  for (const [title, short, han, kanji, emoji] of lexicon) {
    const val = { short, han, kanji, emoji };
    for (const word of new Set([title, han, kanji])) {
      const key = norm(word);
      marks.set(key, marks.has(key) ? null : val);
    }
  }
  function alternatives(ch) {
    const exact = marks.get(norm(ch.title)),
      values = {};
    for (const key of ["short", "han", "kanji", "emoji"]) {
      const supplied = ch[key];
      if (typeof supplied === "string") values[key] = supplied.trim();
      else if (exact) values[key] = exact[key];
    }
    return values;
  }
  function compactPlan(chapters, budgets, measure, policy = "auto", language = "mixed") {
    const order = {
      auto: ["title", "short", "han", "kanji", "emoji"],
      // auto on a Latin-script film skips han and kanji through allowed() below
      plain: ["title", "short"],
      han: ["han", "title", "short", "emoji"],
      kanji: ["kanji", "title", "short", "emoji"],
      emoji: ["emoji", "title", "short", "han", "kanji"],
    }[policy] || ["title", "short"];
    // A Latin-script film is read by an audience that may not read Han characters or kana.
    // In auto mode it gets short English words, emoji and numbers; an explicit policy still wins.
    const cjk = /[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]/;
    const latinFilm = language === "en" || (language === "mixed" && !chapters.some((c) => cjk.test(c.title || "")));
    const allowed = (kind) =>
      !["han", "kanji"].includes(kind) ||
      (policy === "auto" ? !latinFilm && language === "mixed" : language === "mixed") ||
      (kind === "han" ? language === "zh-Hant" : language === "ja");
    const lists = chapters.map((c, i) => {
      const fields = { ...alternatives(c), title: c.title },
        seen = new Set(),
        list = [];
      const add = (kind, s, score) => {
        if (!s || seen.has(norm(s)) || (kind === "emoji" && graphemes(s).length !== 1)) return;
        const width = measure(s, kind);
        if (width > budgets[i] + 1e-5) return;
        seen.add(norm(s));
        list.push({ kind, text: s, width, score, key: norm(s).replace(/[\uFE0E\uFE0F]/g, "") });
      };
      order.forEach((kind, j) => {
        if (allowed(kind) && (!c.literal || kind === "title"))
          add(kind, fields[kind], j === 0 ? 100 : 87 - j * 6);
      });
      add("index", pad(i + 1), 23);
      add("index", String(i + 1), 22);
      list.push({ kind: "tick", text: "", width: 0, score: 0, key: "" });
      return list;
    });
    // Each chapter is a layer. Solve one maximum-weight path across the shot-independent timeline.
    // A repeated symbol between distinct titles is expensive. A fallback is preferable to false precision.
    let prev = [];
    for (let i = 0; i < lists.length; i++) {
      for (const choice of lists[i]) {
        choice.total = i ? -Infinity : choice.score;
        for (const last of prev) {
          const collision =
            choice.key && choice.key === last.key && norm(chapters[i].title) !== norm(chapters[i - 1].title);
          const mixed = choice.kind !== last.kind && choice.key && last.key;
          const score = last.total + choice.score - (collision ? 125 : 0) - (mixed ? 2 : 0);
          if (score > choice.total) {
            choice.total = score;
            choice.last = last;
          }
        }
      }
      prev = lists[i];
    }
    let cursor = prev.reduce((x, y) => (x.total >= y.total ? x : y));
    const result = [];
    for (let i = chapters.length - 1; i >= 0; i--) {
      const { text, kind, width } = cursor;
      result[i] = {
        text,
        kind,
        width,
        budget: budgets[i],
        compact: kind !== "title" && text !== chapters[i].title,
      };
      cursor = cursor.last;
    }
    return result;
  }
  const denseDemo = [
    ["First light at the harbor", "Dawn", "曉", "暁", "🌅"],
    ["Collecting the tickets", "Tickets", "票", "切符", "🎫"],
    ["Waiting on the platform", "Wait", "候車", "待合", "🚉"],
    ["Through the pines", "Pines", "松", "松", "🌲"],
    ["A bridge above the bay", "Bridge", "橋", "橋", "🌉"],
    ["Rain on the windows", "Rain", "雨", "雨", "☔"],
    ["Crossing the headland", "Cape", "岬", "岬", "⛰️"],
    ["The last ferry", "Ferry", "渡輪", "船", "⛴️"],
    ["A bowl of noodles", "Lunch", "麵", "麺", "🍜"],
    ["The quiet station", "Stop", "站", "駅", "🚃"],
    ["A shrine in the hills", "Shrine", "神社", "社", "⛩️"],
    ["Walking the old town", "Walk", "街", "街", "🚶‍♀️"],
    ["Following the tide", "Tide", "潮", "潮", "🌊"],
    ["Postcards at dusk", "Mail", "信", "便り", "💌"],
    ["A lantern in the dark", "Lamp", "燈", "灯", "🏮"],
    ["The way home", "Home", "歸", "帰", "🌙"],
  ].map(([title, short, han, kanji, emoji], i) => ({
    id: "sea-" + pad(i + 1),
    title,
    short,
    han,
    kanji,
    emoji,
    start: [0, 1.4, 2.7, 4.3, 5.1, 7.2, 8, 9.6, 11.4, 13.4, 14.7, 16.2, 18.5, 19.8, 21, 22.4][i],
  }));
  const dense = {
    ...demo,
    version: 2,
    chapters: denseDemo,
    compact: "auto",
    language: "mixed",
    type: "folio",
    size: 116,
    edge: 6,
    aspect: "16:9",
  };

  const color = (p, i) =>
    /^#[a-f\d]{6}$/i.test(p.chapters[i].color)
      ? p.chapters[i].color
      : (palettes[p.palette] || palettes.coast)[i % 6];
  function ink(hex) {
    const lin = [1, 3, 5]
      .map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
      .map((v) => (v < 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2] > 0.21 ? "#101621" : "#fff";
  }
  const families = {
    sans: '"Noto Sans CJK TC","Microsoft JhengHei","PingFang TC","Yu Gothic",sans-serif',
    serif: '"Noto Serif CJK TC","Songti TC","Yu Mincho",serif',
    mono: 'Consolas,"DejaVu Sans Mono","Noto Sans CJK TC",monospace',
  };
  function sheet(canvas, p, t) {
    const ctx = canvas.getContext("2d"),
      keys = Object.keys(styles),
      wide = 1800;
    canvas.width = wide;
    canvas.height = 150 + keys.length * 155;
    ctx.fillStyle = "#11131c";
    ctx.fillRect(0, 0, 1800, canvas.height);
    const write = (s, x, y, sz, c, w = 600) => {
      ctx.font = w + " " + sz + "px " + families.sans;
      ctx.fillStyle = c;
      ctx.fillText(s, x, y);
    };
    write("Progress Bard", 52, 78, 46, "#fcfbf8", 800);
    write("/   Design proof", 415, 76, 27, "#c0b7ff");
    ctx.textAlign = "right";
    write(timecode(t, true) + "   /   " + timecode(p.duration, true), 1748, 77, 23, "#c1c3d2", 500);
    ctx.textAlign = "left";
    const frame = typeof document === "undefined" ? null : document.createElement("canvas");
    keys.forEach((type, i) => {
      const y = 121 + i * 155;
      ctx.fillStyle = i % 2 ? "#1c202d" : "#222635";
      ctx.beginPath();
      ctx.roundRect(38, y, 1724, 147, 13);
      ctx.fill();
      write(pad(i + 1), 66, y + 66, 19, "#9b90e7");
      write(styles[type], 113, y + 66, 24, "#fff");
      const [aw, ah] = (p.aspect || "16:9").split(":").map(Number),
        ratio = aw / ah;
      const w = ratio >= 1 ? 1920 : Math.round(1920 * ratio),
        h = ratio >= 1 ? Math.round(1920 / ratio) : 1920;
      render(frame, { ...p, type }, t, w, h);
      const data = frame.getContext("2d").getImageData(0, 0, w, h).data;
      let lo = 0,
        hi = w * h - 1;
      while (lo <= hi && !data[lo * 4 + 3]) lo++;
      while (hi > lo && !data[hi * 4 + 3]) hi--;
      if (lo <= hi) {
        const sy = Math.floor(lo / w),
          sh = 1 + Math.floor(hi / w) - sy,
          scale = Math.min(1494 / w, 134 / sh);
        ctx.drawImage(
          frame,
          0,
          sy,
          w,
          sh,
          1000 - w * scale * 0.5,
          y + 73 - sh * scale * 0.5,
          w * scale,
          sh * scale,
        );
      }
    });
    return canvas;
  }
  function activeAt(p, t) {
    let i = p.chapters.findIndex((c) => c.start > t);
    return i < 0 ? p.chapters.length - 1 : Math.max(0, i - 1);
  }
  // The layout is a function of geometry and content. A seek changes neither.
  const cache = new WeakMap();
  function clearLayout(canvas) {
    cache.delete(canvas);
  }
  function render(canvas, project, secondsNow, W, H) {
    const p = { ...demo, ...project },
      cs = p.chapters,
      N = cs.length,
      t = clamp(secondsNow, 0, p.duration),
      a = activeAt(p, t),
      sty = p.type;
    if (canvas.width !== W) canvas.width = W;
    if (canvas.height !== H) canvas.height = H;
    const g = canvas.getContext("2d");
    g.clearRect(0, 0, W, H);
    g.save();
    const sc = Math.min(W / 1920, H / 820),
      w = W / sc,
      h = H / sc;
    g.scale(sc, sc);
    const tall = H > W,
      zoom = (clamp(p.size, 50, 200) / 100) * (tall ? 1.38 : 1),
      u = 58 * zoom,
      L = (w * p.margin) / 100,
      R = w - L,
      B = R - L,
      top = p.position === "top",
      dir = top ? 1 : -1;
    const offset = (h * p.edge) / 100,
      y = top ? offset : h - offset - u,
      mid = y + u / 2;
    const current = color(p, a),
      fg = "#fffdf6",
      bg = "#101625",
      alpha = clamp(p.opacity, 5, 100) / 100;
    const font = families[p.font] || families.sans;
    g.globalAlpha = 1;
    g.textAlign = "center";
    g.textBaseline = "middle";
    g.lineJoin = "round";
    function box(x, y, w, h, col, r = 0) {
      if (w <= 0 || h <= 0) return;
      g.fillStyle = col;
      if (!r) {
        g.fillRect(x, y, w, h);
        return;
      }
      g.beginPath();
      g.roundRect(x, y, w, h, Math.min(w / 2, h / 2, r));
      g.fill();
    }
    function poly(arr, c) {
      g.fillStyle = c;
      g.beginPath();
      for (const [x, y] of arr) g.lineTo(x, y);
      g.closePath();
      g.fill();
    }
    function dot(x, y, r, col) {
      g.fillStyle = col;
      g.beginPath();
      g.arc(x, y, r, 0, Math.PI * 2);
      g.fill();
    }
    function face(sz, weight = 700, fam = font) {
      g.font = weight + " " + sz + "px " + fam;
    }
    function txt(s, x, y, c) {
      g.fillStyle = c;
      g.fillText(s, x, y);
    }
    function fit(s, max) {
      if (g.measureText(s).width <= max) return s;
      const z = graphemes(s);
      let lo = 0,
        hi = z.length;
      while (lo < hi) {
        const m = Math.ceil((lo + hi) / 2);
        if (g.measureText(z.slice(0, m).join("") + "…").width <= max) lo = m;
        else hi = m - 1;
      }
      return lo ? z.slice(0, lo).join("") + "…" : "";
    }
    function clip(x, y, w, h, draw) {
      g.save();
      g.beginPath();
      g.rect(x, y, w, h);
      g.clip();
      draw();
      g.restore();
    }
    face(u * 0.51);
    const sums = [0];
    if (p.layout === "text")
      for (const c of cs)
        sums.push(sums.at(-1) + clamp(g.measureText(c.title).width + u * 0.8, u * 1.8, u * 7));
    const boundary = (i) =>
      i === N
        ? R
        : L +
          B *
            (p.layout === "equal"
              ? i / N
              : p.layout === "text"
                ? sums[i] / sums[N]
                : cs[i].start / p.duration);
    const end = cs[a + 1]?.start ?? p.duration,
      local = (t - cs[a].start) / (end - cs[a].start),
      head = boundary(a) + (boundary(a + 1) - boundary(a)) * local;
    const styleIsFull = ["news", "line", "ring"].includes(sty),
      special = ["folio", "tide", "signal"].includes(sty);
    const sz = u * (special ? 0.53 : sty === "paper" ? 0.4845 : 0.51);
    function familyFor(kind) {
      if (kind === "emoji") return '"Apple Color Emoji","Segoe UI Emoji","Noto Color Emoji",' + font;
      if (kind === "kanji")
        return (
          (p.font === "serif"
            ? '"Noto Serif CJK JP","Yu Mincho",'
            : '"Noto Sans CJK JP","Yu Gothic","Hiragino Sans",') + font
        );
      return font;
    }
    function applyType(kind) {
      face(sz, kind === "emoji" ? 400 : 700, familyFor(kind));
    }
    const budgets = cs.map((ch, i) => {
      const wide = boundary(i + 1) - boundary(i),
        gap = Math.min(wide * 0.12, (sty === "capsule" ? 0.13 : sty === "arrow" ? 0.055 : 0.055) * u);
      return Math.max(
        0,
        wide - gap - u * (sty === "arrow" ? 0.62 : sty === "capsule" ? 0.58 : special ? 0.21 : 0.28),
      );
    });
    const signature = JSON.stringify([
      W,
      H,
      sty,
      p.font,
      p.size,
      p.margin,
      p.language,
      p.compact,
      p.labels,
      p.layout,
      p.duration,
      cs.map((c) => [c.start, c.title, c.short, c.han, c.kanji, c.emoji, c.literal]),
    ]);
    let cached = cache.get(canvas);
    if (!cached || cached.signature !== signature) {
      const measured =
        styleIsFull || p.labels === "none"
          ? []
          : compactPlan(
              cs,
              budgets,
              (s, kind) => {
                applyType(kind);
                const m = g.measureText(s);
                return Math.max(
                  m.width,
                  2 * (m.actualBoundingBoxLeft || 0),
                  2 * (m.actualBoundingBoxRight || 0),
                );
              },
              p.compact,
              p.language,
            );
      cached = { signature, plan: Object.freeze(measured.map(Object.freeze)) };
      cache.set(canvas, cached);
    }
    const plan = cached.plan;
    // When the rail is too dense, reserve a stable second scale. Page only at a group boundary.
    let focus = null;
    if (
      special &&
      p.labels === "auto" &&
      N >= 6 &&
      plan.filter((x) => x.kind === "tick").length >= N * 0.35
    ) {
      const slots = B / u >= 17 ? 5 : 3;
      const pitch = Math.min(2.02 * u, (B * 0.44) / slots),
        first = Math.floor(a / slots) * slots;
      const page = cs.slice(first, first + slots);
      const localMarks = compactPlan(
        page,
        page.map(() => pitch - 0.18 * u),
        (s, kind) => {
          applyType(kind);
          const m = g.measureText(s);
          return Math.max(m.width, 2 * m.actualBoundingBoxLeft, 2 * m.actualBoundingBoxRight);
        },
        p.compact,
        p.language,
      );
      focus = { first, slots, pitch, localMarks };
    }
    const brief = plan.flatMap((item, i) => (item.compact ? [i] : []));
    function label(i) {
      if (p.labels === "none" || (p.labels === "current" && i !== a)) return "";
      applyType(plan[i].kind);
      return plan[i].text;
    }
    function chip(text, cx, cy, col = current) {
      face(u * 0.48);
      const s = fit(text, B - u * 0.65),
        width = g.measureText(s).width + u * 0.65;
      cx = clamp(cx, L + width / 2, R - width / 2);
      box(cx - width / 2, cy - u * 0.415, width, u * 0.83, bg + "f5", u * 0.2);
      box(cx - width / 2 + u * 0.13, cy - u * 0.2, u * 0.07, u * 0.4, col);
      txt(s, cx + u * 0.04, cy, fg);
    }
    const anchor = (boundary(a) + boundary(a + 1)) / 2;
    if (special) {
      const folio = sty === "folio",
        signal = sty === "signal",
        hay = folio ? "#fff4d9" : signal ? "#111922" : "#0c3136";
      const accent = folio ? "#b3422f" : signal ? "#befb89" : "#ffcf83",
        soft = folio ? "#5a483b" : signal ? "#a1b4cd" : "#abccc2";
      const rule = mid + dir * u * 0.37,
        baseline = mid - dir * u * 0.085;
      box(L, y, B, u, hay + "f7", u * (folio ? 0.055 : 0.16));
      if (!signal) {
        box(L, rule, B, 1.6, folio ? "#b8a685" : "#699186");
        box(L, rule, head - L, u * 0.046, accent);
      }
      for (let i = 0; i < N; i++) {
        const x = boundary(i),
          z = boundary(i + 1),
          dx = z - x,
          cx = x + dx / 2;
        if (folio) {
          if (i) {
            const major = focus && i % focus.slots === 0;
            const half = focus ? (major ? 0.31 : 0.12) : 0.29;
            if (!focus || major || dx * sc > 3)
              box(x - 0.65, mid - u * half, major ? 2.0 : 1.3, u * half * 2, major ? "#7e634b" : "#bdab8a");
          }
          if (i === a) box(x + 1, y + 1, dx - 2, u - 2, accent, Math.min(u * 0.06, dx / 3));
        } else if (signal) {
          const n = Math.max(1, Math.floor(dx / (u * 0.098)));
          for (let j = 0; j < n; j++) {
            const xx = x + ((j + 0.5) * dx) / n,
              h0 = u * 0.18 * (0.25 + 0.75 * Math.abs(Math.sin(3 * j + 5 * i)));
            const hh = p.reducedMotion ? u * 0.105 : xx < head ? u * (0.045 + (0.11 * (xx - L)) / B) : h0;
            box(
              xx - (dx / n) * 0.29,
              rule - hh / 2,
              (dx / n) * 0.58,
              hh,
              xx < head ? accent : "#637086",
              0.9,
            );
          }
          if (i) box(x, mid - u * 0.32, 1.3, u * 0.43, "#445361");
        } else {
          const r = Math.min(dx * 0.11, u * 0.062);
          dot(cx, rule, r, cx < head ? accent : "#97c4c0");
          if (i === a) dot(cx, rule, r * 0.45, hay);
        }
        const s = label(i);
        if (s)
          txt(
            s,
            cx,
            baseline,
            i === a ? (folio ? "#fff6dc" : accent) : folio ? soft : i < a ? "#f5f2e9" : soft,
          );
      }
      if (p.marker) {
        if (folio) {
          const v = mid + dir * u * 0.49,
            drift = p.reducedMotion ? 0 : Math.sin(6 * t) * u * 0.025;
          poly(
            [
              [head - u * 0.12, v],
              [head + u * 0.12, v],
              [head + u * 0.12 + drift, v + dir * u * 0.31],
              [head + drift, v + dir * u * 0.21],
              [head - u * 0.12 + drift, v + dir * u * 0.31],
            ],
            accent,
          );
          box(head - 1.75, mid + dir * u * 0.36 - 3, 3.5, 6, "#ffce86");
        } else if (signal) {
          box(head - 1.5, rule - u * 0.15, 3, u * 0.3, "#fff");
          poly(
            [
              [head, rule + dir * u * 0.16],
              [head - u * 0.1, rule + dir * u * 0.31],
              [head + u * 0.1, rule + dir * u * 0.31],
            ],
            accent,
          );
        } else {
          const yy = rule + dir * u * (0.085 + (p.reducedMotion ? 0 : 0.05 * Math.sin(local * Math.PI)));
          dot(head, yy, 0.17 * u, "#ffdc952f");
          dot(head, yy, 0.109 * u, accent);
          for (let j = 0; j < 3; j++) {
            const len = u * (0.32 - j * 0.075);
            box(
              head - len / 2 + (p.reducedMotion ? 0 : Math.cos(t * 5 + j) * u * 0.035),
              yy + dir * u * (0.15 + j * 0.055),
              len,
              1.65,
              accent,
            );
          }
        }
      }
      // Keep the current title in one physical location while short labels pass by.
      if (p.labels !== "none" && (brief.length || p.labels === "current")) {
        const cy = mid + dir * u * 1.38;
        face(0.465 * u, 600);
        const available = focus ? B - focus.slots * focus.pitch - 0.25 * u : B;
        const name = fit(cs[a].title, available - 2.15 * u),
          bw = Math.min(B, g.measureText(name).width + 2.03 * u);
        box(L, cy - u * 0.39, bw, u * 0.78, hay + "f8", u * 0.1);
        box(L, cy - u * 0.39, 1.45 * u, u * 0.78, accent, u * 0.09);
        txt(name, L + 1.74 * u + g.measureText(name).width / 2, cy, folio ? "#38281e" : fg);
        face(0.4 * u, 700, families.mono);
        txt(pad(a + 1), L + 0.73 * u, cy, ink(accent));
        if (focus) {
          const { first, slots, pitch, localMarks } = focus;
          const x0 = R - pitch * slots;
          box(x0, cy - 0.39 * u, pitch * slots, 0.78 * u, hay + "fa", u * 0.1);
          const x1 = boundary(first),
            x2 = boundary(Math.min(N, first + slots));
          box(x1, mid - dir * 0.49 * u, x2 - x1, 0.052 * u, accent);
          for (let j = 0; j < localMarks.length; j++) {
            const hot = j + first === a,
              cx = x0 + (j + 0.5) * pitch;
            if (hot) box(cx - 0.5 * pitch, cy - 0.39 * u, pitch, 0.78 * u, accent, 0.07 * u);
            const item = localMarks[j];
            applyType(item.kind);
            txt(item.text || "·", cx, cy, hot ? ink(accent) : folio ? soft : fg);
          }
        }
      }
    } else if (sty === "ring") {
      const radius = u * 0.81,
        cy = mid + dir * u * 0.45,
        cx = L + radius + 0.09 * u;
      face(sz);
      const name = p.labels === "none" ? "" : fit(cs[a].title, B - 2.8 * u);
      const bw = Math.min(B, Math.max(4.8 * u, g.measureText(name).width + 2.5 * u));
      box(L, cy - u * 0.92, bw, 1.84 * u, bg + "ed", u * 0.35);
      for (let i = 0; i < N; i++) {
        const x = (boundary(i) - L) / B,
          z = (boundary(i + 1) - L) / B,
          gap = Math.min(0.005, (z - x) / 5);
        for (const [j, c] of [
          [z, "#41485a"],
          [Math.min(z, (head - L) / B), color(p, i)],
        ]) {
          if (j - x <= gap) continue;
          g.beginPath();
          g.arc(cx, cy, radius * 0.82, (x - 0.25) * 2 * Math.PI, (j - gap - 0.25) * 2 * Math.PI);
          g.lineWidth = u * 0.12;
          g.strokeStyle = c;
          g.stroke();
        }
      }
      face(u * 0.47, 700, families.mono);
      txt(pad(a + 1), cx, cy, fg);
      face(sz);
      g.textAlign = "left";
      txt(name, L + 2 * u, cy - u * 0.25, fg);
      face(u * 0.37, 600, families.mono);
      txt(timecode(Math.ceil(end - t)), L + 2 * u, cy + u * 0.34, current);
    } else if (sty === "news" || sty === "line") {
      const isNews = sty === "news",
        base = top ? y : y + u * 0.9;
      if (isNews) {
        box(L, y, B, u, bg + "ef");
        box(L, y, u * 1.52, u, current);
        face(u * 0.58, 800, families.mono);
        txt(pad(a + 1), L + 0.76 * u, mid, ink(current));
      }
      face(u * 0.53);
      g.textAlign = "left";
      if (!isNews) {
        g.shadowColor = "#000";
        g.shadowBlur = 8 * sc;
        g.shadowOffsetY = sc * 2;
        g.lineWidth = 4;
        g.strokeStyle = "#0008";
      }
      const title = fit((isNews ? "" : pad(a + 1) + "    /    ") + cs[a].title, B - u * 5.5),
        tx = isNews ? L + u * 1.85 : L,
        ty = mid + (isNews ? 0 : dir * 0.11 * u);
      if (p.labels !== "none") {
        if (!isNews) g.strokeText(title, tx, ty);
        txt(title, tx, ty, fg);
      }
      g.textAlign = "right";
      face(u * 0.42, 600, families.mono);
      txt(timecode(Math.floor(t)), R - (isNews ? u * 0.3 : 0), ty, fg);
      g.shadowBlur = 0;
      g.shadowOffsetY = 0;
      for (let i = 0; i < N; i++) {
        const x = boundary(i),
          ww = boundary(i + 1) - x,
          track = ww - Math.min(6, ww * 0.1);
        box(x, base, track, u * 0.11, "#858995cc");
        box(x, base, clamp(head - x, 0, track), u * 0.11, isNews ? color(p, i) : fg);
      }
    } else {
      const rail = sty === "rail",
        cat = sty === "cat",
        paper = sty === "paper",
        ticks = sty === "ticks",
        arrow = sty === "arrow",
        cap = sty === "capsule";
      if (rail || ticks) box(L - u * 0.13, y - u * 0.15, B + u * 0.26, u * 1.3, bg + "e8", u * 0.26);
      const trackY = mid + dir * u * 0.25;
      if (rail) {
        box(L, trackY - u * 0.04, B, 0.08 * u, "#7d8393");
        box(L, trackY - u * 0.04, head - L, 0.08 * u, current);
      }
      const nib = Math.min(u * 0.25, ...cs.map((c, i) => (boundary(i + 1) - boundary(i)) * 0.14));
      for (let i = 0; i < N; i++) {
        const left = boundary(i),
          right = boundary(i + 1),
          wide = right - left,
          gap = Math.min(wide * 0.12, (cap ? 0.13 : arrow ? 0.055 : 0.055) * u);
        const x = left + (i ? gap / 2 : 0),
          ww = right - (i === N - 1 ? 0 : gap / 2) - x,
          cx = x + ww / 2,
          col = color(p, i),
          played = clamp(head - x, 0, ww);
        const s = label(i);
        if (rail || ticks) {
          if (rail) {
            dot(cx, trackY, Math.min(u * 0.12, ww * 0.3), col);
            if (i === a) dot(cx, trackY, Math.min(u * 0.06, ww * 0.15), bg);
          } else {
            const num = Math.max(1, Math.round(ww / (u * 0.135)));
            for (let j = 0; j < num; j++) {
              const xx = x + (j * ww) / num,
                ht = (j % 5 ? 0.21 : 0.3) * u;
              box(xx, trackY - ht / 2, (ww / num) * 0.6, ht, xx < head ? col : "#60677a", 1);
            }
          }
          txt(s, cx, mid - dir * u * 0.185, i === a ? col : fg);
          continue;
        }
        g.save();
        g.beginPath();
        if (arrow) {
          g.moveTo(x, y);
          g.lineTo(x + ww - (i === N - 1 ? 0 : nib), y);
          g.lineTo(x + ww, mid);
          g.lineTo(x + ww - (i === N - 1 ? 0 : nib), y + u);
          g.lineTo(x, y + u);
          if (i) g.lineTo(x + nib, mid);
          g.closePath();
        } else if (paper) {
          const dy = u * 0.065 * (i % 2 ? 1 : -1);
          g.moveTo(x, y - dy);
          g.lineTo(x + ww, y + dy);
          g.lineTo(x + ww, y + u - dy * 0.5);
          g.lineTo(x, y + u + dy * 0.5);
          g.closePath();
        } else g.roundRect(x, y, ww, u, cap ? u * 0.5 : cat ? 0 : u * 0.1);
        g.clip();
        box(x, y - u * 0.1, ww, u * 1.2, col);
        if (!paper) {
          g.globalAlpha = p.shade / 100;
          box(x + played, y, ww - played, u, bg);
          g.globalAlpha = 1;
          box(x + played, y + u * 0.91, ww - played, u * 0.09, col);
          txt(
            s,
            cx,
            mid,
            ink(
              "#" +
                [1, 3, 5]
                  .map((n) =>
                    Math.round(
                      parseInt(col.slice(n, n + 2), 16) * (1 - p.shade / 100) +
                        (parseInt(bg.slice(n, n + 2), 16) * p.shade) / 100,
                    )
                      .toString(16)
                      .padStart(2, "0"),
                  )
                  .join(""),
            ),
          );
          if (played > 0)
            clip(x, y, played, u, () => {
              box(x, y, ww, u, col);
              txt(s, cx, mid, ink(col));
            });
        } else {
          box(x, y + u * 0.81, ww, u * 0.12, "#1b182520");
          box(x, y + u * 0.81, played, u * 0.12, ink(col));
          txt(s, cx, mid - u * 0.03, ink(col));
        }
        g.restore();
      }
      if (p.marker) {
        if (cat) {
          const px = u * 0.085,
            ax = clamp(head, L + 7 * px, R - 7 * px),
            ay = (top ? y + u + px : y - 12 * px) - (p.reducedMotion ? 0 : Math.abs(Math.sin(t * 9)) * px);
          const art = [
            "..#.....#....",
            "..##...##....",
            "..#######....",
            ".#########.##",
            ".##o###o##..#",
            ".####p####..#",
            "..###########",
            "...#########.",
            "...########..",
            !p.reducedMotion && Math.floor(t * 7) % 2 ? "...##...##..." : "....##...##..",
          ];
          for (const outline of [1, 0])
            art.forEach((row, j) =>
              [...row].forEach((v, i) => {
                if (v !== ".")
                  box(
                    ax + (i - 6.5 - outline) * px,
                    ay + (j - outline) * px,
                    px * (1 + outline * 2) + 0.3,
                    px * (1 + outline * 2) + 0.3,
                    outline ? "#1b172b" : v === "o" ? bg : v === "p" ? "#ff7255" : fg,
                  );
              }),
            );
        } else if (rail) {
          dot(head, trackY, 0.18 * u, fg);
          dot(head, trackY, 0.103 * u, current);
        } else if (ticks) box(head - 0.025 * u, trackY - u * 0.24, 0.05 * u, u * 0.48, fg);
        else {
          const yy = top ? y + u : y;
          poly(
            [
              [head, yy + dir * u * 0.04],
              [head - 0.156 * u, yy + dir * u * 0.24],
              [head + 0.156 * u, yy + dir * u * 0.24],
            ],
            fg,
          );
        }
      }
      if (brief.includes(a) && p.labels !== "none")
        chip(pad(a + 1) + "   " + cs[a].title, anchor, mid + dir * u * (cat && p.marker ? 2.18 : 1.28));
    }
    if (alpha < 1) {
      g.globalCompositeOperation = "destination-in";
      g.globalAlpha = alpha;
      g.shadowColor = "transparent";
      box(0, 0, w, h, "#fff");
    }
    g.restore();
    return { active: a, head: head * sc, brief, plan, focus };
  }
  ProgressBard = {
    render,
    clearLayout,
    sheet,
    parse,
    validate,
    seconds,
    timecode,
    activeAt,
    cues,
    suggest,
    styles,
    palettes,
    color,
    demo,
    dense,
    graphemes,
    alternatives,
    compactPlan,
  };
})();

export default ProgressBard;
