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
  try { await document.fonts.load(`600 20px "${FAMILY}"`); } catch (e) { /* system font then */ }

  // ------------------------------------------------------------------ state
  const S = { film: "overnight-proof", look: "paper", palette: "kiln", rider: "loaf", place: "top",
              names: "inside", mine: null };
  const video = $("video"), bar = $("bar"), frame = $("frame");

  const clock = (s) => {
    s = Math.max(0, Math.round(s));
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
    drawList();
    drawPicks();
    drawLooks();
    drawPeel();
    command();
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
        // the first film opens on a moment with something to see, unless the visitor moved already
        // with reduced motion the first film stands still, at a moment partway through
        const at = first && still ? 0.42 * f.project.duration : first ? f.start : 0;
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
  let lastK = -1, hold = false;
  function drawStage() {
    const [w, h] = contentBox();
    const pw = Math.round(w * dpr), ph = Math.round(h * dpr);
    if (bar.width !== pw || bar.height !== ph) {
      bar.width = pw; bar.height = ph; bar.style.width = w + "px"; bar.style.height = h + "px";
    }
    const ctx = bar.getContext("2d");
    ctx.clearRect(0, 0, pw, ph);
    const d = P.data.duration, t = Math.min(Math.max(video.currentTime || 0, 0), d);
    let k = 0;
    if (!hold) k = BardScene.render(C, ctx, t, pw, ph).k;
    else for (let i = 0; i < P.data.chapters.length; i++) if (P.data.chapters[i].start <= t) k = i;
    drawLoupe(t, pw, ph);
    $("scrub").value = Math.round((1000 * t) / d);
    $("clock").textContent = `${clock(t / P.scale)} / ${clock(P.real)}`;
    if (k !== lastK) { lastK = k; markNow(k); }
    // the harbour: the paper moon rises and the ovens warm as the film plays
    const p = t / d;
    $("moon").setAttribute("transform", `translate(0 ${Math.round(150 - 130 * p)})`);
    document.querySelectorAll(".oven").forEach((o) => { o.style.opacity = (0.2 + 0.8 * p).toFixed(2); });
  }
  // The close-up: the bar around the playhead, drawn again at three times the size by the same renderer.
  const loupe = $("loupe"), big = document.createElement("canvas");
  function drawLoupe(t, pw, ph) {
    // Zoom so a name is about 15 CSS px tall (names are about 8.5/1000 of the frame width): 3x on a
    // desktop, about 5x on a phone, where the close-up then shows the current chapter and its neighbours.
    const css = loupe.clientWidth || 300, zoom = Math.min(6, Math.max(2.5, 15 / (0.0085 * css)));
    const lw = Math.round(css * dpr), W = Math.round(lw * zoom), Hh = Math.round((W * ph) / pw);
    const bh = Math.round(W * 0.042);
    big.width = W; big.height = bh;
    const g = big.getContext("2d");
    g.fillStyle = "#000"; g.fillRect(0, 0, W, bh);
    if (video.videoWidth) {
      g.imageSmoothingEnabled = false;
      const top = S.place === "top" ? 0 : Hh - bh;
      g.drawImage(video, 0, (top / Hh) * video.videoHeight, video.videoWidth, (bh / Hh) * video.videoHeight, 0, 0, W, bh);
    }
    if (!hold) {
      g.save(); if (S.place === "bottom") g.translate(0, bh - Hh);
      BardScene.render(C, g, t, W, Hh); g.restore();
    }
    if (loupe.width !== lw || loupe.height !== bh) { loupe.width = lw; loupe.height = bh; }
    const x = Math.min(Math.max((W * t) / P.data.duration - lw * 0.5, 0), W - lw);
    loupe.getContext("2d").drawImage(big, x, 0, lw, bh, 0, 0, lw, bh);
  }
  function loop() {
    drawStage();
    if (!still || !video.paused) requestAnimationFrame(loop);
  }
  function setPaused(paused) {
    $("play").classList.toggle("paused", paused);
    $("play").setAttribute("aria-label", paused ? "Play" : "Pause");
  }
  $("play").addEventListener("click", () => { if (video.paused) video.play(); else video.pause(); });
  video.addEventListener("play", () => { setPaused(false); requestAnimationFrame(loop); });
  video.addEventListener("pause", () => { setPaused(true); drawStage(); });
  video.addEventListener("seeked", drawStage);
  $("scrub").addEventListener("input", (e) => { video.currentTime = (e.target.value / 1000) * P.data.duration; drawStage(); });
  const holdOn = (on) => { hold = on; $("hold").setAttribute("aria-pressed", String(on)); $("withoutTag").hidden = !on; drawStage(); };
  $("hold").addEventListener("pointerdown", (e) => { e.preventDefault(); holdOn(true); });
  ["pointerup", "pointerleave", "pointercancel"].forEach((ev) => $("hold").addEventListener(ev, () => hold && holdOn(false)));
  $("hold").addEventListener("keydown", (e) => { if (e.key === " " || e.key === "Enter") { e.preventDefault(); if (!e.repeat) holdOn(!hold); } });
  window.addEventListener("resize", drawStage);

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
      b.addEventListener("click", () => { video.currentTime = P.data.chapters[i].start + 0.04; drawStage(); });
      li.append(b);
      ol.append(li);
    });
    lastK = -1;
    const sc = $("scaled");
    if (S.mine) {
      sc.hidden = false;
      sc.textContent = `Scaled preview: your ${clock(P.real)} film is shown in ${clock(P.data.duration)}, every chapter in proportion.` +
        (S.mine.guessed ? " The length was not given, so the last chapter is shown as long as an average one." : "");
    } else sc.hidden = true;
    $("edit").textContent = S.mine ? "Edit your list" : "Paste your own";
  }
  function markNow(k) {
    const items = $("chapters").children;
    for (let i = 0; i < items.length; i++) {
      items[i].classList.toggle("now", i === k);
      items[i].classList.toggle("done", i < k);
    }
    const now = items[k];
    if (now && $("editor").hidden) {
      const ol = $("chapters");
      if (now.offsetTop < ol.scrollTop || now.offsetTop + now.offsetHeight > ol.scrollTop + ol.clientHeight)
        ol.scrollTo({ top: now.offsetTop - ol.clientHeight / 3, behavior: still ? "auto" : "smooth" });
    }
  }
  const asText = () => P.rows.map((r) => `${clock(r.start)} ${r.title}${r.bar ? " | " + r.bar : ""}`).join("\n");
  $("edit").addEventListener("click", () => {
    $("paste").value = S.mine ? S.mine.text : asText();
    $("length").value = S.mine && !S.mine.guessed ? clock(S.mine.length) : (S.mine ? "" : clock(P.real));
    $("problems").textContent = "";
    $("editor").hidden = false; $("chapters").hidden = true; $("edit").hidden = true;
    $("paste").focus();
  });
  const closeEditor = () => { $("editor").hidden = true; $("chapters").hidden = false; $("edit").hidden = false; };
  $("cancel").addEventListener("click", () => { S.mine = null; closeEditor(); recompile(); drawStage(); });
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
    drawStage();
  });

  // ------------------------------------------------------------ pickers
  const pressed = (root, attr, value) => root.querySelectorAll(`[${attr}]`).forEach((b) => b.setAttribute("aria-pressed", String(b.getAttribute(attr) === value)));
  const lookPick = $("lookPick"), minis = {};
  for (const L of D.looks) {
    const b = document.createElement("button"), cv = document.createElement("canvas"), n = document.createElement("strong"), s = document.createElement("span");
    b.type = "button"; b.dataset.look = L.id; n.textContent = L.name; s.textContent = L.line;
    b.append(cv, n, s);
    b.addEventListener("click", () => { S.look = L.id; pressed(lookPick, "data-look", L.id); recompile(); drawStage(); });
    lookPick.append(b);
    minis[L.id] = cv;
  }
  pressed(lookPick, "data-look", S.look);
  const swatches = $("palettePick");
  for (const p of D.palettes) {
    const b = document.createElement("button");
    b.type = "button"; b.dataset.palette = p.id; b.title = `${p.id}: ${p.note}`; b.setAttribute("aria-label", `Colours ${p.id}`);
    for (const c of p.colours.slice(0, 4)) { const i = document.createElement("i"); i.style.background = c; b.append(i); }
    b.addEventListener("click", () => { S.palette = p.id; pressed(swatches, "data-palette", p.id); recompile(); drawStage(); });
    swatches.append(b);
  }
  pressed(swatches, "data-palette", S.palette);
  for (const r of D.riders) {
    const o = document.createElement("option");
    o.value = r.id; o.textContent = r.id === "none" ? "none" : `${r.id} (${r.suit})`;
    $("riderPick").append(o);
  }
  $("riderPick").value = S.rider;
  $("riderPick").addEventListener("change", (e) => { S.rider = e.target.value; recompile(); drawStage(); });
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
    S.place = b.dataset.place; pressed(document, "data-place", S.place); recompile(); drawStage();
  }));
  document.querySelectorAll("[data-names]").forEach((b) => b.addEventListener("click", () => {
    S.names = b.dataset.names; pressed(document, "data-names", S.names); recompile(); drawStage();
  }));

  // The look buttons: each a slice of the current frame with that look's bar, refreshed a few times a second.
  const scratch = document.createElement("canvas");
  function slice(cv, look, palette, rider, project, t, source, cssW) {
    // drawn at 2.5 times the button's width; the window around the playhead is shown
    const cw = Math.round(cssW * dpr), w = Math.round(cw * 2.5), h = Math.round((w * 9) / 16), bh = Math.round(w * 0.042);
    const top = S.place === "top" ? 0 : h - bh;
    scratch.width = w; scratch.height = bh;
    const g = scratch.getContext("2d");
    g.fillStyle = "#000"; g.fillRect(0, 0, w, bh);
    if (source && (source.videoWidth || source.naturalWidth)) {
      const sw = source.videoWidth || source.naturalWidth, sh = source.videoHeight || source.naturalHeight;
      const s = Math.max(w / sw, h / sh);
      g.imageSmoothingEnabled = false;
      g.drawImage(source, (w - sw * s) / 2, (h - sh * s) / 2 - top, sw * s, sh * s);
    }
    const d = project.data.duration, tt = Math.min(t, d);
    g.save(); g.translate(0, -top);
    BardScene.render(compiled(project, look, palette, rider, S.place, S.names), g, tt, w, h);
    g.restore();
    const x = Math.min(Math.max((w * tt) / d - cw * 0.5, 0), w - cw);
    cv.width = cw; cv.height = bh;
    cv.getContext("2d").drawImage(scratch, x, 0, cw, bh, 0, 0, cw, bh);
  }
  let lastPicks = 0;
  function drawPicks(force) {
    const now = performance.now();
    if (!force && now - lastPicks < 250) return;
    lastPicks = now;
    for (const L of D.looks) slice(minis[L.id], L.id, S.palette, S.rider, P, video.currentTime || 0, video, minis[L.id].clientWidth || 180);
  }
  setInterval(() => { if (!document.hidden && !video.paused) drawPicks(); }, 300);

  // ------------------------------------------------------- five looks
  const posters = {};
  for (const [id, f] of Object.entries(D.films)) { const im = new Image(); im.src = f.poster; posters[id] = im; im.onload = () => { drawLooks(); drawPeel(); }; }
  const lookList = $("lookList"), strips = {};
  for (const L of D.looks.filter((x) => x.id !== "classic")) {
    const li = document.createElement("li"), about = document.createElement("div"), h = document.createElement("h3");
    const p = document.createElement("p"), b = document.createElement("button"), card = document.createElement("div");
    const cv = document.createElement("canvas"), tag = document.createElement("small");
    about.className = "about"; card.className = "strip-card";
    h.textContent = L.name; p.textContent = L.why;
    b.type = "button"; b.className = "link"; b.textContent = "Try this look on your chapters";
    b.addEventListener("click", () => {
      S.look = L.id; pressed(lookPick, "data-look", L.id); recompile(); drawStage();
      $("theatre").scrollIntoView({ behavior: still ? "auto" : "smooth" });
    });
    const sc = D.showcase[L.id];
    tag.textContent = `--skin ${L.id} --palette ${sc.palette}${sc.rider === "crab" ? "" : " --rider " + sc.rider}`;
    about.append(h, p, b); card.append(cv, tag); li.append(about, card); lookList.append(li);
    strips[L.id] = cv;
  }
  const filmProjects = {};
  const filmProject = (id) => filmProjects[id] || (filmProjects[id] = { key: id, data: D.films[id].project, real: D.films[id].project.duration, scale: 1, rows: D.films[id].project.chapters });
  let looksT = 0.38;
  function drawLooks() {
    for (const id of Object.keys(strips)) {
      const cv = strips[id], sc = D.showcase[id], f = D.films[sc.film];
      // drawn at twice the card's width, then the window around the playhead is shown
      const cw = Math.round((cv.clientWidth || 800) * dpr), w = cw * 2, h = Math.round((w * 9) / 16), bh = Math.round(w * 0.05);
      scratch.width = w; scratch.height = bh;
      const g = scratch.getContext("2d");
      g.fillStyle = "#000"; g.fillRect(0, 0, w, bh);
      const im = posters[sc.film];
      if (im.complete && im.naturalWidth) { g.imageSmoothingEnabled = false; g.drawImage(im, 0, 0, w, h); }
      const pr = filmProject(sc.film), C2 = compiled(pr, id, sc.palette, sc.rider, "top", "inside");
      BardScene.render(C2, g, looksT * f.project.duration, w, h);
      // the window opens on a chapter start, so no name is cut on the left: of the starts before the
      // playhead, the one that puts the playhead nearest 55% of the window
      const ch = f.project.chapters, d = f.project.duration, px = w * looksT;
      let x = 0, best = Infinity;
      for (const c of ch) {
        const cx = (w * c.start) / d;
        if (cx > px) break;
        const off = Math.abs(px - cx - 0.55 * cw);
        if (off < best) { best = off; x = cx; }
      }
      x = Math.min(Math.max(x, 0), w - cw);
      cv.width = cw; cv.height = bh;
      cv.getContext("2d").drawImage(scratch, x, 0, cw, bh, 0, 0, cw, bh);
    }
  }
  // The looks play slowly while they are on screen (or stand still if motion is reduced).
  let looksOn = false;
  new IntersectionObserver((es) => { looksOn = es.some((e) => e.isIntersecting); }).observe(lookList);
  if (!still) setInterval(() => { if (looksOn && !document.hidden) { looksT = (looksT + 0.004) % 1; drawLooks(); } }, 120);

  // ------------------------------------------------------------- peel
  const peel = $("peelCanvas");
  function drawPeel() {
    const w = Math.round((peel.clientWidth || 700) * dpr), h = Math.round((w * 9) / 16);
    peel.width = w; peel.height = h;
    const g = peel.getContext("2d"), cut = Math.round((w * $("peelRange").value) / 100);
    const f = D.films[S.film], im = posters[S.film];
    // right: a checkerboard for transparency
    const sq = Math.max(8, Math.round(w / 64));
    for (let y = 0; y < h; y += sq) for (let x = 0; x < w; x += sq) { g.fillStyle = ((x + y) / sq) % 2 ? "#CFCFCF" : "#F2F2F2"; g.fillRect(x, y, sq, sq); }
    g.save(); g.beginPath(); g.rect(0, 0, cut, h); g.clip();
    g.fillStyle = "#000"; g.fillRect(0, 0, w, h);
    if (im && im.complete && im.naturalWidth) {
      const s = Math.min(w / im.naturalWidth, h / im.naturalHeight);
      g.imageSmoothingEnabled = false;
      g.drawImage(im, (w - im.naturalWidth * s) / 2, (h - im.naturalHeight * s) / 2, im.naturalWidth * s, im.naturalHeight * s);
    }
    g.restore();
    BardScene.render(C, g, 0.42 * P.data.duration, w, h);
    g.fillStyle = "#F7EFDF"; g.fillRect(cut - Math.round(2 * dpr), 0, Math.round(4 * dpr), h);
    g.fillStyle = "#1F1A16"; g.fillRect(cut - Math.round(14 * dpr), h / 2 - 14 * dpr, Math.round(28 * dpr), Math.round(28 * dpr));
    g.fillStyle = "#F7EFDF"; g.font = `${Math.round(16 * dpr)}px sans-serif`; g.textAlign = "center"; g.textBaseline = "middle";
    g.fillText("↔", cut, h / 2);
    void f;
  }
  $("peelRange").addEventListener("input", drawPeel);
  $("tryClassic").addEventListener("click", () => {
    S.look = "classic"; pressed(lookPick, "data-look", "classic"); recompile(); drawStage();
    $("theatre").scrollIntoView({ behavior: still ? "auto" : "smooth" });
  });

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
  setFilm(S.film);
  video.addEventListener("loadeddata", () => { drawStage(); drawPicks(true); drawPeel(); }, { once: false });
  requestAnimationFrame(loop);
  new ResizeObserver(() => { drawPicks(true); drawLooks(); drawPeel(); }).observe(document.body);
})().catch((e) => {
  console.error(e);
  const n = document.getElementById("noscript");
  if (n) { n.textContent = "The theatre could not start in this browser. You can still read on and make your own below."; n.style.display = "block"; }
});
