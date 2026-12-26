/* Progress Bard site: the chapter theatre.
   The bar is drawn by scene.js (the same renderer as the gallery and the desk) from scenes generated
   by scripts/site_build.py. Chapters a visitor pastes stay in this page's memory. */
"use strict";
(async function () {
  document.documentElement.classList.add("js");
  const $ = (id) => document.getElementById(id);
  const FAMILY = "Atkinson Hyperlegible Next";
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const D = await (await fetch("data/site.json")).json();
  const PACK = await (async () => {
    const res = await fetch("data/scenes.json.gz");
    const text = await new Response(res.body.pipeThrough(new DecompressionStream("gzip"))).text();
    return JSON.parse(text);
  })();
  try { await Promise.all([document.fonts.load(`600 20px "${FAMILY}"`), document.fonts.load(`500 14px "Bard Mono"`)]); } catch (e) { /* system fonts then */ }

  // ------------------------------------------------------------------ state
  const S = { film: "overnight-proof", look: "paper", palette: "kiln", rider: "loaf", place: "top",
              names: "inside", mine: null };
  const video = $("video"), bar = $("bar"), frame = $("frame");

  const clock = (s) => {
    s = Math.max(0, Math.floor(s + 1e-6));   // round down, as players do: short of 0:21 reads 0:20
    const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = String(s % 60).padStart(2, "0");
    return h ? `${h}:${String(m).padStart(2, "0")}:${r}` : `${m}:${r}`;
  };
  const sceneOf = (look, palette, rider) => {
    const refs = PACK.scenes[`${look}|${palette}|${rider}`];
    return Object.assign({}, PACK.table[refs[0]], { layers: refs.slice(1).map((r) => PACK.table[r]) });
  };
  const cache = new Map();
  // Compile a look for a project, with the edge and names chosen on the page.
  function compiled(project, look, palette, rider, place, names) {
    const key = [project.key, look, palette, rider, place, names].join("|");
    if (cache.has(key)) return cache.get(key);
    const sc = sceneOf(look, palette, rider);
    const controls = JSON.parse(JSON.stringify(sc.controls));
    if (controls.place) controls.place.value = place;
    if (controls.names && controls.names.options.includes(names)) controls.names.value = names;
    const c = BardScene.compile(project.data, Object.assign({}, sc, { controls }), { family: JSON.stringify(FAMILY) });
    if (cache.size > 80) cache.clear();
    cache.set(key, c);
    return c;
  }

  // ------------------------------------------------------- chapter lists
  const TIME = String.raw`(?:\d{1,2}:)?\d{1,3}:\d{2}(?:[.,]\d{1,3})?`;
  const LEAD = new RegExp(String.raw`^\s*[\[(]?(${TIME})[\])]?\s*(?:[-–—:|·.]\s*)?(.+?)\s*$`);
  const TAIL = new RegExp(String.raw`^\s*(.+?)\s*(?:[-–—:|·]\s*)?[\[(]?(${TIME})[\])]?\s*$`);
  const seconds = (code) => code.replace(",", ".").split(":").reduce((v, p) => v * 60 + parseFloat(p), 0);
  const SMALL = new Set("a an the of and or to in on at for with into from by my our your".split(" "));
  const shortWord = (title) => {
    const words = title.split(/\s+/).map((w) => w.replace(/^[.,:;!?"'()[\]]+|[.,:;!?"'()[\]]+$/g, ""));
    if (words.length < 2) return "";
    const w = words.find((x) => x && !SMALL.has(x.toLowerCase()));
    return w ? w[0].toUpperCase() + w.slice(1) : "";
  };
  // The rules make.py follows: time first or last on a line, other lines ignored, a missing 0:00 gets
  // an "Intro", two chapters may not start together.
  function parse(text) {
    const rows = [], notes = [];
    for (let line of text.split(/\r?\n/)) {
      line = line.trim().replace(/^\uFEFF/, "").replace(/^[-*•]+/, "").trim();
      if (!line) continue;
      let m = LEAD.exec(line), t, title;
      if (m) { t = m[1]; title = m[2]; } else if ((m = TAIL.exec(line))) { t = m[2]; title = m[1]; }
      if (!m || !title.trim()) continue;
      const [name, label = ""] = title.split(" | ");
      rows.push({ start: seconds(t), title: name.trim(), bar: label.trim() });
    }
    if (!rows.length) return { error: "No chapter lines found. Write one a line, like 0:00 Intro." };
    rows.sort((a, b) => a.start - b.start);
    if (rows[0].start > 0) { rows.unshift({ start: 0, title: "Intro", bar: "" }); notes.push("Your list did not start at 0:00, so an Intro was added, as make.py does."); }
    for (let i = 1; i < rows.length; i++) {
      if (rows[i].start === rows[i - 1].start) return { error: `Two chapters start at ${clock(rows[i].start)}.` };
    }
    if (rows.length > 200) return { error: "That is more than 200 chapters; the bar takes at most 200." };
    return { rows, notes };
  }
  // A project for scene.js. Pasted chapters are mapped onto the example film's length, keeping their
  // proportions; `length` is the real film's length (the last chapter ends there).
  function projectFor() {
    const film = D.films[S.film], d = film.project.duration;
    if (!S.mine) return { key: S.film, data: film.project, real: d, scale: 1, rows: film.project.chapters };
    const { rows, length } = S.mine, k = d / length;
    const chapters = rows.map((r, i) => {
      const c = { id: `c${i + 1}`, start: r.start * k, title: r.title };
      if (r.bar) c.bar = r.bar;
      const s = shortWord(r.title);
      if (s) c.short = s;
      return c;
    });
    const data = Object.assign({}, film.project, { duration: d, chapters, language: "en", compact: {} });
    return { key: "mine:" + S.mine.stamp + ":" + S.film, data, real: length, scale: k, rows };
  }

  // ----------------------------------------------------------- the stage
  let P = projectFor(), C = null;
  function recompile() {
    P = projectFor();
    C = compiled(P, S.look, S.palette, S.rider, S.place, S.names);
    for (const L of D.looks) rolls[L.id].C = compiled(P, L.id, S.palette, S.rider, S.place, S.names);
    drawList();
    command();
    lastK = -1;
    drawStage(true);
  }
  const films = {};
  let filmToken = 0, opened = false;
  function setFilm(id) {
    S.film = id;
    const f = D.films[id];
    // The host answers Range requests with the whole file, which leaves a streamed video unseekable
    // (seekable [0,0]): load each film once as a Blob and play it from memory, where every frame
    // can be reached. A failed fetch falls back to the plain URL (playable, not seekable).
    const token = ++filmToken, first = !opened;
    opened = true;
    (films[id] ||= fetch(f.src).then((r) => (r.ok ? r.blob() : Promise.reject(r.status))).then((b) => URL.createObjectURL(b)))
      .catch(() => f.src)
      .then((url) => {
        if (token !== filmToken) return;
        video.src = url;
        // the first film opens on a moment with something to see; with reduced motion it stands still there
        const at = first ? (f.start || 0) : 0;
        if (at) video.addEventListener("loadedmetadata", () => { if (video.currentTime < 0.5) video.currentTime = at; }, { once: true });
        if (first && still) setPaused(true);
        else video.play().catch(() => setPaused(true));
      });
    video.poster = f.poster;
    frame.classList.toggle("portrait", f.size[1] > f.size[0]);
    recompile();
  }
  function contentBox() {
    const f = D.films[S.film], W = frame.clientWidth, H = frame.clientHeight;
    const aspect = f.size[0] / f.size[1];
    return W / H > aspect ? [Math.round(H * aspect), H] : [W, Math.round(W / aspect)];
  }
  const now = () => Math.min(Math.max(video.currentTime || 0, 0), P.data.duration);
  const chapterAt = (t) => { let k = 0; const ch = P.data.chapters; for (let i = 0; i < ch.length; i++) if (ch[i].start <= t) k = i; return k; };
  let lastK = -1, hold = false;
  function drawStage(force) {
    const [w, h] = contentBox();
    const pw = Math.round(w * dpr), ph = Math.round(h * dpr);
    if (bar.width !== pw || bar.height !== ph) {
      bar.width = pw; bar.height = ph; bar.style.width = w + "px"; bar.style.height = h + "px";
    }
    const ctx = bar.getContext("2d");
    ctx.clearRect(0, 0, pw, ph);
    const d = P.data.duration, t = now();
    if (!hold) BardScene.render(C, ctx, t, pw, ph);
    const k = chapterAt(t);
    $("scrub").value = Math.round((1000 * t) / d);
    $("clock").textContent = `${clock(t / P.scale)} / ${clock(P.real)}`;
    if (k !== lastK) { lastK = k; markNow(k); }
    if (rollsOn || force) drawRolls(t);
  }

  // ------------------------------------------------------------ the rolls
  // Every look, drawn by the same renderer for the same chapters at the same second, enlarged so a
  // chapter name reads at about 22 CSS px (17 on a phone). All rolls share one window of the timeline, so the playhead
  // is one line through all five. The film strip under each bar is the frame playing now.
  const rollList = $("rollList"), rolls = {}, ruler = $("ruler"), playline = $("playline");
  for (const L of D.looks) {
    const b = document.createElement("button"), name = document.createElement("span"), n = document.createElement("strong");
    const s = document.createElement("small"), s2 = document.createElement("small"), on = document.createElement("span"), cv = document.createElement("canvas");
    b.type = "button"; b.className = "roll" + (L.id === "classic" ? " classic" : ""); b.dataset.look = L.id;
    b.setAttribute("aria-label", `${L.name}: ${L.line}`);
    name.className = "name"; n.textContent = L.name; s.textContent = L.line; s.className = "long";
    s2.textContent = L.short; s2.className = "short"; on.className = "on"; on.textContent = "On the film";
    name.append(n, s, s2, on); b.append(name, cv); rollList.append(b);
    b.addEventListener("click", () => { if (dragged) return; choose(L.id); });
    rolls[L.id] = { cv, b, C: null };
  }
  function choose(look) {
    S.look = look;
    $("layer").dataset.look = look;
    for (const L of D.looks) rolls[L.id].b.setAttribute("aria-pressed", String(L.id === look));
    recompile();
  }
  let view = { W: 1, x0: 0, cw: 1 };
  function windowFor(t, cw) {
    if (window.PB_WINDOW) {           // [from, to] in seconds: a fixed window, for the social card
      const [a, b] = window.PB_WINDOW, d = P.data.duration, W = (cw * d) / (b - a);
      return { W, x0: (W * a) / d, cw, px: (W * t) / d };
    }
    const narrow = cw < 500, target = narrow ? 17 : 22;      // CSS px for a chapter name
    const W = Math.max(cw * 1.6, target / 0.0085);
    const px = (W * t) / P.data.duration;
    const x0 = Math.min(Math.max(px - cw * 0.42, 0), Math.max(0, W - cw));
    return { W, x0, cw, px };
  }
  function drawRolls(t) {
    const first = rolls[D.looks[0].id].cv, cw = first.clientWidth;
    if (!cw) return;
    const f = D.films[S.film], aspect = f.size[1] / f.size[0];
    view = windowFor(t, cw);
    const { W, x0 } = view, H = W * aspect;
    for (const L of D.looks) {
      const r = rolls[L.id], cv = r.cv, ch = cv.clientHeight;
      const pw = Math.round(cw * dpr), ph = Math.round(ch * dpr);
      if (cv.width !== pw || cv.height !== ph) { cv.width = pw; cv.height = ph; }
      const g = cv.getContext("2d");
      const top = S.place === "top" ? 0 : H - ch;
      g.setTransform(1, 0, 0, 1, 0, 0);
      g.fillStyle = "#10244A"; g.fillRect(0, 0, pw, ph);
      if (video.videoWidth) {
        g.imageSmoothingEnabled = false;
        const vw = video.videoWidth, vh = video.videoHeight;
        g.drawImage(video, (x0 / W) * vw, (top / H) * vh, (cw / W) * vw, (ch / H) * vh, 0, 0, pw, ph);
      }
      if (!hold && r.C) {
        g.setTransform(1, 0, 0, 1, Math.round(-x0 * dpr), Math.round(-top * dpr));
        BardScene.render(r.C, g, t, Math.round(W * dpr), Math.round(H * dpr), { x: Math.round(x0 * dpr), w: pw });
        g.setTransform(1, 0, 0, 1, 0, 0);
      }
      // the shared playhead, as a notch on the roll's two edges: it never crosses a name
      const nx = Math.round((view.px - x0) * dpr - dpr), nw = Math.round(2 * dpr), nh = Math.round(7 * dpr);
      g.fillStyle = "#F23857"; g.fillRect(nx, 0, nw, nh); g.fillRect(nx, ph - nh, nw, nh);
    }
    drawRuler(t);
    const box = $("rolls").getBoundingClientRect(), cr = first.getBoundingClientRect();
    const x = cr.left - box.left + view.px - x0;
    playline.style.transform = `translateX(${(x - 1).toFixed(1)}px)`;

    $("playtime").textContent = clock(t / P.scale);
  }
  const STEPS = [1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600];
  function drawRuler() {
    const cw = ruler.clientWidth, chh = ruler.clientHeight, pw = Math.round(cw * dpr), ph = Math.round(chh * dpr);
    if (ruler.width !== pw || ruler.height !== ph) { ruler.width = pw; ruler.height = ph; }
    const g = ruler.getContext("2d"), { W, x0 } = view, d = P.data.duration, k = P.scale;
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, cw, chh);
    // real seconds per CSS px, and a label step that keeps labels about 80 px apart
    const spp = d / k / W, step = STEPS.find((s) => s / spp >= 80) || 3600, minor = step / (step >= 10 && step % 5 === 0 ? 5 : 2);
    const xOf = (real) => (W * real * k) / d - x0;
    g.fillStyle = "#F4F9FF"; g.font = `500 14px "Bard Mono", monospace`; g.textBaseline = "alphabetic";
    const a = Math.floor((x0 * spp) / minor) * minor, b = ((x0 + cw) * spp);
    for (let s = a; s <= b + minor; s += minor) {
      const x = Math.round(xOf(s)) + 0.5, major = Math.abs(s / step - Math.round(s / step)) < 1e-6;
      g.fillRect(x - 0.5, chh - (major ? 10 : 5), 1, major ? 10 : 5);
      if (major && x > 2 && x < cw - 30 && Math.abs(x - (view.px - x0)) > 58) g.fillText(clock(s), x + 4, chh - 14);
    }
    // chapter starts: a notch in the playhead colour's opposite, ice
    for (const c of P.data.chapters) {
      const x = Math.round((W * c.start) / d - x0);
      if (x >= 0 && x <= cw) g.fillRect(x - 1, chh - 16, 3, 16);
    }
  }
  let rollsOn = true;
  new IntersectionObserver((es) => { rollsOn = es.some((e) => e.isIntersecting); if (rollsOn) drawRolls(now()); }).observe($("rolls"));

  // Drag the rolls to move through the film; a press without a drag chooses the look.
  let drag = null, dragged = false;
  $("rolls").addEventListener("pointerdown", (e) => {
    if (e.button !== 0) return;
    drag = { x: e.clientX, t: now(), playing: !video.paused, id: e.pointerId, moved: false };
    dragged = false;
  });
  $("rolls").addEventListener("pointermove", (e) => {
    if (!drag || e.pointerId !== drag.id) return;
    const dx = e.clientX - drag.x;
    if (!drag.moved && Math.abs(dx) < 5) return;
    if (!drag.moved) { drag.moved = true; dragged = true; $("rolls").setPointerCapture(drag.id); if (drag.playing) video.pause(); }
    video.currentTime = Math.min(Math.max(drag.t - (dx / view.W) * P.data.duration, 0), P.data.duration - 0.05);
    drawStage(true);
  });
  const endDrag = () => {
    if (!drag) return;
    if (drag.moved && drag.playing) video.play().catch(() => {});
    drag = null;
    setTimeout(() => { dragged = false; }, 0);
  };
  $("rolls").addEventListener("pointerup", endDrag);
  $("rolls").addEventListener("pointercancel", endDrag);
  $("rolls").addEventListener("keydown", (e) => {
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    e.preventDefault();
    // right: the next chapter's start; left: this chapter's start, or the one before if we are at it
    const ch = P.data.chapters, t = now(), k = chapterAt(t);
    const to = e.key === "ArrowRight" ? Math.min(k + 1, ch.length - 1) : Math.max(t - ch[k].start < 1 ? k - 1 : k, 0);
    video.currentTime = ch[to].start + 0.04;
    drawStage(true);
  });

  // one animation loop at most: it runs while the film plays (or always, unless motion is reduced)
  let looping = false;
  function loop() {
    looping = false;
    drawStage();
    if (!still || !video.paused) kick();
  }
  function kick() { if (!looping) { looping = true; requestAnimationFrame(loop); } }
  function setPaused(paused) {
    $("play").classList.toggle("paused", paused);
    $("play").setAttribute("aria-label", paused ? "Play" : "Pause");
  }
  $("play").addEventListener("click", () => { if (video.paused) video.play(); else video.pause(); });
  video.addEventListener("play", () => { setPaused(false); kick(); });
  video.addEventListener("pause", () => { setPaused(true); drawStage(true); });
  video.addEventListener("seeked", () => drawStage(true));
  $("scrub").addEventListener("input", (e) => { video.currentTime = (e.target.value / 1000) * P.data.duration; drawStage(true); });
  const holdOn = (on) => { hold = on; $("hold").setAttribute("aria-pressed", String(on)); $("withoutTag").hidden = !on; drawStage(true); };
  $("hold").addEventListener("pointerdown", (e) => { e.preventDefault(); holdOn(true); });
  ["pointerup", "pointerleave", "pointercancel"].forEach((ev) => $("hold").addEventListener(ev, () => hold && holdOn(false)));
  $("hold").addEventListener("keydown", (e) => { if (e.key === " " || e.key === "Enter") { e.preventDefault(); if (!e.repeat) holdOn(!hold); } });
  window.addEventListener("resize", () => drawStage(true));

  // ------------------------------------------------------ chapter sheet
  function drawList() {
    const ol = $("chapters");
    ol.textContent = "";
    P.rows.forEach((r, i) => {
      const li = document.createElement("li"), b = document.createElement("button"), tm = document.createElement("time");
      b.type = "button";
      tm.textContent = clock(r.start);
      const name = document.createElement("span");
      name.textContent = r.title;
      b.append(tm, name);
      b.addEventListener("click", () => { video.currentTime = P.data.chapters[i].start + 0.04; drawStage(true); });
      li.append(b);
      ol.append(li);
    });
    const sc = $("scaled");
    if (S.mine) {
      sc.hidden = false;
      sc.textContent = `Scaled preview: your ${clock(P.real)} film is shown in ${clock(P.data.duration)}, every chapter in proportion.` +
        (S.mine.guessed ? " The length was not given, so the last chapter is shown as long as an average one." : "");
    } else sc.hidden = true;
    $("edit").textContent = S.mine ? "Edit your chapters" : "Paste your chapters";
    $("all").textContent = `All ${P.rows.length} chapters`;
  }
  function markNow(k) {
    const near = $("near");
    near.textContent = "";
    for (const [i, cls] of [[k - 1, "past"], [k, "now"], [k + 1, "next"]]) {
      const r = P.rows[i];
      if (!r) continue;
      const li = document.createElement("li"), tm = document.createElement("time"), n = document.createElement("span");
      li.className = cls; tm.textContent = clock(r.start); n.className = "name"; n.textContent = r.title;
      li.append(tm, n); near.append(li);
    }
    const items = $("chapters").children;
    for (let i = 0; i < items.length; i++) items[i].classList.toggle("now", i === k);
  }
  $("all").addEventListener("click", () => {
    const open = $("chapters").hidden;
    $("chapters").hidden = !open; $("all").setAttribute("aria-expanded", String(open));
  });
  const asText = () => P.rows.map((r) => `${clock(r.start)} ${r.title}${r.bar ? " | " + r.bar : ""}`).join("\n");
  function openEditor() {
    $("paste").value = S.mine ? S.mine.text : asText();
    $("length").value = S.mine && !S.mine.guessed ? clock(S.mine.length) : (S.mine ? "" : clock(P.real));
    $("problems").textContent = "";
    $("editor").hidden = false; $("chapters").hidden = true; $("near").hidden = true;
    document.querySelector(".sheet-actions").hidden = true;
    $("sheet").scrollIntoView({ behavior: still ? "auto" : "smooth", block: "nearest" });
    $("paste").focus({ preventScroll: true });
    $("paste").select();
  }
  $("edit").addEventListener("click", openEditor);
  $("pasteTop").addEventListener("click", openEditor);
  const closeEditor = () => { $("editor").hidden = true; $("near").hidden = false; document.querySelector(".sheet-actions").hidden = false; $("all").setAttribute("aria-expanded", "false"); };
  $("cancel").addEventListener("click", () => { S.mine = null; closeEditor(); recompile(); });
  $("editor").addEventListener("submit", (e) => {
    e.preventDefault();
    const text = $("paste").value, got = parse(text);
    if (got.error) { $("problems").textContent = got.error; return; }
    const lengthText = $("length").value.trim();
    let length = 0, guessed = false;
    const last = got.rows[got.rows.length - 1].start;
    if (lengthText) {
      if (!new RegExp(`^${TIME}$`).test(lengthText) && !/^\d+$/.test(lengthText)) { $("problems").textContent = "Write the length like 12:30 or 1:02:15."; return; }
      length = /^\d+$/.test(lengthText) ? +lengthText : seconds(lengthText);
      if (length <= last) { $("problems").textContent = `The film must be longer than its last chapter start (${clock(last)}).`; return; }
    } else {
      guessed = true;
      length = got.rows.length > 1 ? last + last / (got.rows.length - 1) : 60;
    }
    $("problems").textContent = got.notes.join("\n");
    S.mine = { rows: got.rows, length, guessed, text, stamp: Date.now() };
    closeEditor();
    recompile();
    video.currentTime = 0;
    video.play().catch(() => {});
    $("theatre").scrollIntoView({ behavior: still ? "auto" : "smooth" });
  });

  // ------------------------------------------------------------ pickers
  const pressed = (root, attr, value) => root.querySelectorAll(`[${attr}]`).forEach((b) => b.setAttribute("aria-pressed", String(b.getAttribute(attr) === value)));
  const swatches = $("palettePick");
  for (const p of D.palettes) {
    const b = document.createElement("button");
    b.type = "button"; b.dataset.palette = p.id; b.title = `${p.id}: ${p.note}`; b.setAttribute("aria-label", `Colours: ${p.id}`);
    for (const c of p.colours.slice(0, 4)) { const i = document.createElement("i"); i.style.background = c; b.append(i); }
    b.addEventListener("click", () => { S.palette = p.id; pressed(swatches, "data-palette", p.id); recompile(); });
    swatches.append(b);
  }
  pressed(swatches, "data-palette", S.palette);
  for (const r of D.riders) {
    const o = document.createElement("option");
    o.value = r.id; o.textContent = r.id === "none" ? "none" : `${r.id} (${r.suit})`;
    $("riderPick").append(o);
  }
  $("riderPick").value = S.rider;
  $("riderPick").addEventListener("change", (e) => { S.rider = e.target.value; recompile(); });
  for (const [id, f] of Object.entries(D.films)) {
    const o = document.createElement("option"); o.value = id; o.textContent = f.title; $("filmPick").append(o);
  }
  $("filmPick").addEventListener("change", (e) => {
    const f = D.films[e.target.value];
    S.palette = f.palette; S.rider = f.rider;
    pressed(swatches, "data-palette", S.palette); $("riderPick").value = S.rider;
    setFilm(e.target.value);
  });
  document.querySelectorAll("[data-place]").forEach((b) => b.addEventListener("click", () => {
    S.place = b.dataset.place; pressed(document, "data-place", S.place); recompile();
  }));
  document.querySelectorAll("[data-names]").forEach((b) => b.addEventListener("click", () => {
    S.names = b.dataset.names; pressed(document, "data-names", S.names); recompile();
  }));

  // ------------------------------------------------------------- peel
  // The frame playing in the theatre, with the chosen look, as the finished film and as the layer.
  const peel = $("peelCanvas");
  function drawPeel() {
    // the frame at 1.5 times the width of this picture, centred, from its top edge: the film's subject
    // sits by the seam and the bar keeps its real place along the top; 2:1 on the page
    const cw = peel.clientWidth || 700, chh = Math.round(cw / 2), f = D.films[S.film];
    const w = Math.round(cw * dpr), h = Math.round(chh * dpr);
    if (peel.width !== w || peel.height !== h) { peel.width = w; peel.height = h; }
    const g = peel.getContext("2d"), cut = Math.round((w * $("peelRange").value) / 100), t = now();
    const W = cw * 1.5, H = W * (f.size[1] / f.size[0]), x0 = (W - cw) / 2;
    const top = S.place === "top" ? 0 : H - chh;
    const sq = Math.round(12 * dpr);
    for (let y = 0; y < h; y += sq) for (let x = 0; x < w; x += sq) { g.fillStyle = ((x + y) / sq) % 2 ? "#D5DEEE" : "#F4F9FF"; g.fillRect(x, y, sq, sq); }
    g.save(); g.beginPath(); g.rect(0, 0, cut, h); g.clip();
    g.fillStyle = "#10244A"; g.fillRect(0, 0, w, h);
    if (video.videoWidth) {
      g.imageSmoothingEnabled = false;
      const vw = video.videoWidth, vh = video.videoHeight;
      g.drawImage(video, (x0 / W) * vw, (top / H) * vh, (cw / W) * vw, (chh / H) * vh, 0, 0, w, h);
    }
    g.restore();
    g.setTransform(1, 0, 0, 1, Math.round(-x0 * dpr), Math.round(-top * dpr));
    BardScene.render(C, g, t, Math.round(W * dpr), Math.round(H * dpr), { x: Math.round(x0 * dpr), w });
    g.setTransform(1, 0, 0, 1, 0, 0);
    // the seam, and a handle on it: a square with two arrows
    const s = Math.round(dpr), hs = Math.round(34 * dpr), hy = Math.round(h * 0.62);
    g.fillStyle = "#F23857"; g.fillRect(cut - 1.5 * s, 0, 3 * s, h);
    g.fillRect(cut - hs / 2, hy - hs / 2, hs, hs);
    g.fillStyle = "#FFFFFF";
    g.beginPath(); g.moveTo(cut - 11 * s, hy); g.lineTo(cut - 3 * s, hy - 7 * s); g.lineTo(cut - 3 * s, hy + 7 * s); g.closePath(); g.fill();
    g.beginPath(); g.moveTo(cut + 11 * s, hy); g.lineTo(cut + 3 * s, hy - 7 * s); g.lineTo(cut + 3 * s, hy + 7 * s); g.closePath(); g.fill();
  }
  $("peelRange").addEventListener("input", drawPeel);
  let peelOn = false;
  new IntersectionObserver((es) => { peelOn = es.some((e) => e.isIntersecting); if (peelOn) drawPeel(); }).observe(peel);
  setInterval(() => { if (peelOn && !document.hidden && !video.paused) drawPeel(); }, 120);

  // ------------------------------------------------------------ command
  function command() {
    const flags = [];
    if (S.look !== "paper") flags.push(`--skin ${S.look}`);
    if (S.palette !== "vellum") flags.push(`--palette ${S.palette}`);
    if (S.rider !== "crab") flags.push(`--rider ${S.rider}`);
    if (S.names === "none") flags.push("--names none");
    if (S.place === "bottom") flags.push("--place bottom");
    const code = $("cmd").querySelector("code");
    code.textContent = "";
    const lines = ["git clone https://github.com/snowyukitty/progress-bard", "cd progress-bard",
      'python -m pip install "Pillow>=10.1" numpy regex'];
    code.append(lines.join("\n") + "\npython make.py my-film.mp4 chapters.txt");
    if (flags.length) { const s = document.createElement("span"); s.className = "hl"; s.textContent = " " + flags.join(" "); code.append(s); }
  }
  $("copy").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText($("cmd").innerText); $("copy").textContent = "Copied"; }
    catch (e) { $("copy").textContent = "Select and copy"; }
    setTimeout(() => { $("copy").textContent = "Copy"; }, 1600);
  });
  $("download").addEventListener("click", () => {
    const text = (S.mine ? S.mine.rows.map((r) => `${clock(r.start)} ${r.title}${r.bar ? " | " + r.bar : ""}`).join("\n") : asText()) + "\n";
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
    a.download = "chapters.txt";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  });

  // --------------------------------------------------------------- go
  for (const L of D.looks) rolls[L.id].b.setAttribute("aria-pressed", String(L.id === S.look));
  $("layer").dataset.look = S.look;
  setFilm(S.film);
  video.addEventListener("loadeddata", () => { drawStage(true); drawPeel(); });
  kick();
  new ResizeObserver(() => { drawStage(true); drawPeel(); }).observe(document.body);
})().catch((e) => {
  console.error(e);
  const n = document.getElementById("noscript");
  if (n) { n.textContent = "The theatre could not start in this browser. You can still read on and make your own below."; n.style.display = "block"; }
});
