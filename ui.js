(() => {
  "use strict";
  const $ = (id) => document.getElementById(id),
    F = window.ProgressBard,
    copy = (x) => JSON.parse(JSON.stringify(x)),
    D = F.dense;
  const icons = {
    folder: "M3 6h7l2 2h9v12H3zM3 11h18",
    save: "M4 3h13l4 4v14H4z M8 21v-8h9v8 M8 3v5h8V3",
    download: "M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5",
    video: "M2 6h13v12H2z M15 10l7-4v12l-7-4",
    play: "M6 4l13 8-13 8z",
    pause: "M7 4h3v16H7z M14 4h3v16h-3z",
    full: "M4 9V4h5m6 0h5v5m0 6v5h-5M4 15v5h5",
    mix: "M3 6h3c5 0 6 12 12 12h3m-3-3 3 3-3 3M3 18h3q2 0 4-3m4-6q2-3 4-3h3m-3-3 3 3-3 3",
    lock: "M5 10h14v11H5z M8 10V7a4 4 0 0 1 8 0v3 M12 15v2",
    paste: "M9 5H5v16h14V5h-4 M9 3h6v4H9z M9 12h6 M9 16h4",
    plus: "M4 12h16 M12 4v16",
    close: "M6 6l12 12M18 6 6 18",
    undo: "M4 5v6h6 M4 11C9 1 23 6 20 15c-1 4-6 6-10 4",
  };
  function svg(name) {
    return (
      '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="' +
      icons[name] +
      '" ' +
      (["play", "pause"].includes(name) ? 'fill="currentColor"' : "") +
      "/></svg>"
    );
  }
  document
    .querySelectorAll("[data-ico]")
    .forEach((el) => el.insertAdjacentHTML("afterbegin", svg(el.dataset.ico)));
  let p = copy(D),
    t = 10.2,
    play = false,
    previous = 0,
    undo = [],
    alarm,
    videoURL,
    videoSize,
    aspect = "16:9",
    active = -1,
    busy = false,
    cancelled = false;
  const film = $("film"),
    c = $("over"),
    surface = $("surface"),
    ranges = ["size", "edge", "margin", "opacity", "shade"];
  function toast(s) {
    $("msg").textContent = s;
    $("msg").hidden = false;
    clearTimeout(alarm);
    alarm = setTimeout(() => ($("msg").hidden = true), 3800);
  }
  function stash() {
    undo.push(copy(p));
    if (undo.length > 50) undo.shift();
    $("undo").disabled = false;
  }
  function update(fn) {
    const next = copy(p);
    try {
      fn(next);
      F.validate(next.chapters, next.duration);
      stash();
      p = next;
      sync();
    } catch (e) {
      toast(e.message);
      sync();
    }
  }
  function dimensions(side = 1920) {
    let [x, y] = aspect.split(":").map(Number);
    let k = side / Math.max(x, y);
    return [x, y].map((q) => 2 * Math.round((k * q) / 2));
  }
  function resize() {
    const [w, h] = dimensions(),
      r = w / h / (16 / 9);
    surface.style.width = Math.min(1, r) * 100 + "%";
    surface.style.height = Math.min(1, 1 / r) * 100 + "%";
    $("dimensions").textContent = w + " × " + h;
    const bg = $("bg").value;
    surface.className = "surface " + bg;
    $("art").hidden = bg !== "coast";
    film.hidden = bg !== "video";
    $("aspect").value = aspect;
    $("aspect").disabled = bg === "video";
    if (film.hidden) film.pause();
    else if (videoURL && film.readyState >= 1) {
      film.currentTime = Math.min(t, film.duration);
      if (play) film.play().catch(() => stop());
    }
  }
  function paint() {
    const [w, h] = dimensions(),
      res = F.render(c, p, t, w, h);
    lastInfo = res;
    const fingerprint = JSON.stringify([p.type, p.compact, res.plan.map((v) => [v.text, v.kind])]);
    if (fingerprint !== prevPlan) {
      for (const button of document.querySelectorAll(".row .mark")) button.textContent = "·";
      prevPlan = fingerprint;
      const seen = {};
      res.plan.forEach((v, i) => {
        const b = $("rows").children[i]?.querySelector(".mark");
        if (b) {
          b.textContent = v.kind === "index" ? "#" : v.text || "·";
          b.title =
            "Edit compact labels · " +
            v.kind +
            " · " +
            v.text +
            " · " +
            Math.round(v.budget) +
            " design units";
        }
        seen[v.kind] = (seen[v.kind] || 0) + 1;
      });
      $("summary").textContent = res.plan.length
        ? Object.entries(seen)
            .map(
              ([name, n]) =>
                n +
                " " +
                {
                  title: "full",
                  short: "short",
                  han: "Hanzi",
                  kanji: "kanji",
                  emoji: "emoji",
                  index: "number",
                  tick: "tick",
                }[name],
            )
            .join("   /   ") + "   ·   Click a mark to edit."
        : "This treatment shows the current title only, or labels are hidden.";
    }
    if (!$("art").hidden) window.coast($("art"), t);
    const f = (t / p.duration) * 100;
    $("played").style.width = f + "%";
    $("knob").style.left = f + "%";
    $("seek").setAttribute("aria-valuenow", t);
    $("seek").setAttribute("aria-valuemax", p.duration);
    $("clock").innerHTML =
      F.timecode(Math.floor(t)) + " <span>/ " + F.timecode(Math.ceil(p.duration)) + "</span>";
    if (active !== res.active) {
      active = res.active;
      [...$("rows").children].forEach((el, i) => el.classList.toggle("active", i === active));
    }
    $("notice").textContent = res.focus
      ? "Focus · chapters " +
        (res.focus.first + 1) +
        "–" +
        (res.focus.first + res.focus.localMarks.length) +
        " on a second scale."
      : res.brief.length
        ? res.brief.length + " compact labels. Select a chapter number to seek."
        : "Click a number to seek or a color to customize it.";
  }
  function seek(time) {
    t = Math.max(0, Math.min(p.duration, time));
    if (!film.hidden && videoURL && film.readyState >= 1) film.currentTime = Math.min(t, film.duration);
    paint();
  }
  function stop() {
    play = false;
    film.pause();
    $("play").innerHTML = svg("play");
    cancelAnimationFrame(frame);
  }
  let frame, lastInfo, prevPlan, editing;
  function tick(now) {
    if (!play) return;
    t = film.hidden ? t + ((now - previous) * parseFloat($("rate").value)) / 1000 : film.currentTime;
    previous = now;
    if (t >= p.duration || (!film.hidden && film.ended)) {
      t = Math.min(t, p.duration);
      stop();
    } else frame = requestAnimationFrame(tick);
    paint();
  }
  function toggle() {
    if (play) {
      stop();
      cards();
      return;
    }
    if (t >= p.duration || (!film.hidden && film.ended)) seek(0);
    play = true;
    previous = performance.now();
    $("play").innerHTML = svg("pause");
    if (!film.hidden)
      film.play().catch(() => {
        stop();
        toast("Cannot play this film.");
      });
    frame = requestAnimationFrame(tick);
  }
  $("play").onclick = c.onclick = toggle;
  $("rate").onchange = () => {
    film.playbackRate = parseFloat($("rate").value);
  };
  $("full").onclick = async () => {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else await $("player").requestFullscreen();
    } catch (e) {
      toast("Open in a standalone browser for fullscreen.");
    }
  };
  const seekbar = $("seek");
  function scrub(ev) {
    const box = seekbar.getBoundingClientRect();
    seek((p.duration * (ev.clientX - box.left)) / box.width);
  }
  seekbar.onpointerup = () => cards();
  seekbar.onpointerdown = (e) => {
    seekbar.setPointerCapture(e.pointerId);
    scrub(e);
  };
  seekbar.onpointermove = (e) => {
    if (seekbar.hasPointerCapture(e.pointerId)) scrub(e);
  };
  document.addEventListener("keydown", (e) => {
    if (document.querySelector("dialog[open]") || /INPUT|SELECT|TEXTAREA/.test(e.target.tagName)) return;
    if (e.code === "Space") {
      e.preventDefault();
      toggle();
    }
    if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
      e.preventDefault();
      seek(t + (e.key === "ArrowLeft" ? -1 : 1) * (e.shiftKey ? 5 : 1 / Number($("fps").value)));
    }
  });
  const fields = ["short", "han", "kanji", "emoji"];
  function edit(i) {
    stop();
    editing = i;
    const ch = p.chapters[i];
    $("markName").textContent = i + 1 + "  /  " + ch.title;
    $("literal").checked = !!ch.literal;
    const values = F.alternatives(ch);
    for (const key of fields) $(key).value = values[key] || "";
    const info = lastInfo?.plan[i];
    $("markWidth").textContent = info
      ? "Selected treatment · " +
        Math.round(info.width) +
        " of " +
        Math.round(info.budget) +
        " design units used. Mark choices depend on neighboring labels and font metrics."
      : "Choose a segmented treatment to preview marks.";
    $("markError").textContent = "";
    $("markBox").showModal();
  }
  $("suggestMark").onclick = () => {
    const v = F.alternatives({ title: p.chapters[editing].title });
    if (!Object.keys(v).length) {
      $("markError").textContent = "No exact dictionary entry. Add your own wording.";
      return;
    }
    for (const k of fields) $(k).value = v[k] || "";
    $("markError").textContent = "";
  };
  $("applyMark").onclick = () => {
    const emoji = $("emoji").value.trim();
    if (emoji && F.graphemes(emoji).length !== 1) {
      $("markError").textContent = "Use a single emoji sequence.";
      return;
    }
    update((o) => {
      o.chapters[editing].literal = $("literal").checked;
      for (const k of fields) o.chapters[editing][k] = $(k).value.trim();
    });
    $("markBox").close();
  };
  $("editMark").onclick = () => edit(Math.max(0, active));
  function row(ch, i) {
    const r = document.createElement("div");
    r.className = "row";
    r.innerHTML =
      '<button class="ico mono jump" title="Seek to chapter">' +
      String(i + 1).padStart(2, "0") +
      '</button><input type="color" aria-label="Chapter color"><input type="text" class="tc" aria-label="Chapter start"><input type="text" class="grow" aria-label="Title"><button class="mark" aria-label="Edit compact label">···</button><button class="ico del" title="Remove chapter">' +
      svg("close") +
      "</button>";
    const [jump, color, start, title, mark, del] = r.children;
    mark.onclick = () => edit(i);
    jump.onclick = () => seek(ch.start);
    color.value = F.color(p, i);
    start.value = F.timecode(ch.start, true);
    start.readOnly = i === 0;
    title.value = ch.title;
    title.title = ch.evidence ? ch.title + " / Source · " + ch.evidence : ch.title;
    color.onchange = () => {
      stash();
      ch.color = color.value;
      paint();
      cards();
    };
    start.onchange = () => {
      try {
        const next = copy(p);
        next.chapters[i].start = F.seconds(start.value);
        F.validate(next.chapters, p.duration);
        stash();
        ch.start = next.chapters[i].start;
        [...$("track").querySelectorAll("i")][i - 1].style.left = (100 * ch.start) / p.duration + "%";
        paint();
      } catch (e) {
        toast(e.message);
      }
      start.value = F.timecode(ch.start, true);
    };
    title.onchange = () => {
      if (!title.value.trim()) {
        title.value = ch.title;
        toast("A title is required.");
        return;
      }
      stash();
      ch.title = title.value.trim();
      title.title = ch.evidence ? ch.title + " / Source · " + ch.evidence : ch.title;
      paint();
      cards();
      toast("Title updated. Review any custom marks.");
    };
    del.disabled = p.chapters.length === 1;
    del.onclick = () =>
      update((o) => {
        o.chapters.splice(i, 1);
        o.chapters[0].start = 0;
      });
    return r;
  }
  function showRows() {
    prevPlan = null;
    const old = $("rows").scrollTop;
    $("rows").replaceChildren(...p.chapters.map(row));
    $("rows").scrollTop = old;
    active = -1;
    $("duration").value = F.timecode(p.duration, true);
    $("count").textContent = p.chapters.length;
    $("track")
      .querySelectorAll("i")
      .forEach((el) => el.remove());
    for (const ch of p.chapters.slice(1)) {
      const m = document.createElement("i");
      m.style.left = (100 * ch.start) / p.duration + "%";
      $("track").appendChild(m);
    }
  }
  const options = Object.keys(F.styles),
    palettes = Object.keys(F.palettes);
  for (const type of options) {
    const el = document.createElement("button");
    el.className = "card";
    el.value = type;
    el.innerHTML = "<canvas></canvas><div>" + F.styles[type] + "</div>";
    el.onclick = () => update((o) => (o.type = type));
    $("gallery").appendChild(el);
  }
  function cards() {
    const [w, h] = dimensions(550);
    const src = document.createElement("canvas");
    const sg = src.getContext("2d", { willReadFrequently: true });
    for (const card of $("gallery").children) {
      const type = card.value;
      card.setAttribute("aria-pressed", p.type === type);
      const canvas = card.firstChild;
      F.render(src, { ...p, type }, t, w, h);
      const pix = sg.getImageData(0, 0, w, h).data;
      let first = 0,
        last = w * h - 1;
      while (first < last && !pix[first * 4 + 3]) first++;
      while (last > first && !pix[last * 4 + 3]) last--;
      const sy = Math.floor(first / w),
        sh = 1 + Math.floor(last / w) - sy;
      canvas.width = 480;
      canvas.height = 154;
      const ctx = canvas.getContext("2d"),
        scale = Math.min(452 / w, 130 / sh);
      ctx.drawImage(src, 0, sy, w, sh, 240 - (w * scale) / 2, 77 - (sh * scale) / 2, w * scale, sh * scale);
    }
  }
  const palNames = ["Coast", "Tea", "Ink", "Pop", "Dusk", "Navy", "Signal"];
  palettes.forEach((name, i) => {
    const b = document.createElement("button");
    b.title = palNames[i] + " · Replace all chapter colors";
    b.value = name;
    b.innerHTML = F.palettes[name]
      .slice(0, 4)
      .map((c) => '<i style="background:' + c + '"></i>')
      .join("");
    b.onclick = () =>
      update((o) => {
        o.palette = name;
        o.chapters.forEach((ch) => delete ch.color);
      });
    $("palette").appendChild(b);
  });
  for (const id of ["layout", "position", "compact"])
    for (const el of $(id).children)
      el.onclick = () =>
        update((o) => {
          o[id] = el.value;
          if (id === "compact" && ["han", "kanji"].includes(o.compact)) o.language = "mixed";
        });
  for (const id of ["font", "labels", "marker", "language", "reducedMotion"])
    $(id).onchange = () => update((o) => (o[id] = $(id).type === "checkbox" ? $(id).checked : $(id).value));
  for (const id of ranges) {
    let moving = false;
    $(id).oninput = () => {
      if (!moving) stash();
      moving = true;
      p[id] = +$(id).value;
      $(id).nextElementSibling.textContent = p[id] + "%";
      paint();
    };
    $(id).onchange = () => {
      moving = false;
      cards();
    };
  }
  function sync() {
    for (const c of p.chapters) if (!c.id) c.id = crypto.randomUUID();

    for (const k of ["position", "layout", "palette", "compact"])
      for (const el of $(k).children) el.classList.toggle("picked", p[k] === el.value);
    for (const k of ranges) {
      $(k).value = p[k];
      $(k).nextElementSibling.textContent = p[k] + "%";
    }
    for (const k of ["labels", "font", "language"]) $(k).value = p[k];
    $("reducedMotion").checked = p.reducedMotion;
    $("marker").checked = p.marker;
    $("undo").disabled = !undo.length;
    showRows();
    cards();
    resize();
    seek(t);
  }
  $("undo").onclick = () => {
    if (undo.length) {
      p = undo.pop();
      sync();
    }
  };
  $("split").onclick = () => {
    const start = Math.round(t * 1000) / 1000,
      i = F.activeAt(p, start) + 1;
    if (start >= p.duration || p.chapters.some((ch) => Math.abs(ch.start - start) < 0.001)) {
      toast("Move between two chapter boundaries.");
      return;
    }
    update((o) => o.chapters.splice(i, 0, { start, title: "New chapter", id: crypto.randomUUID() }));
    const input = $("rows").children[i]?.querySelector(".grow");
    if (input) {
      input.focus();
      input.select();
    }
  };
  $("duration").onchange = () => update((o) => (o.duration = F.seconds($("duration").value)));
  $("reset").onclick = () =>
    update((o) => {
      for (const k of Object.keys(D)) if (!["duration", "chapters"].includes(k)) o[k] = D[k];
      o.chapters.forEach((x) => delete x.color);
    });
  $("denseStudy").onclick = () => {
    stop();
    stash();
    p = copy(window.bindingStudy);
    t = 45.1;
    aspect = "16:9";
    $("bg").value = "coast";
    sync();
  };
  $("resetDemo").onclick = () => {
    stop();
    stash();
    t = 10.2;
    p = copy(D);
    aspect = "16:9";
    $("bg").value = "coast";
    sync();
  };
  $("mix").onclick = () =>
    update((o) => {
      const pick = (list, x) => {
        const z = list.filter((k) => k !== x);
        return z[Math.floor(Math.random() * z.length)];
      };
      o.type = pick(options, p.type);
      o.palette = pick(palettes, p.palette);
      o.chapters.forEach((ch) => delete ch.color);
      o.font = o.type === "paper" ? "serif" : "sans";
    });
  $("aspect").onchange = () => {
    aspect = $("aspect").value;
    resize();
    paint();
    cards();
  };
  $("bg").onchange = () => {
    stop();
    if ($("bg").value === "video") aspect = videoSize;
    resize();
    paint();
  };
  function inputFile(id, fn) {
    $(id).onchange = async (ev) => {
      const f = ev.target.files[0];
      ev.target.value = "";
      if (!f) return;
      try {
        await fn(f);
      } catch (e) {
        if ($("pasteBox").open) $("importError").textContent = e.message;
        else toast(e.message);
      }
    };
  }
  $("pick").onclick = () => $("source").click();
  inputFile("source", (f) => {
    stop();
    const url = URL.createObjectURL(f),
      v = document.createElement("video");
    v.preload = "metadata";
    v.muted = true;
    v.onerror = () => {
      URL.revokeObjectURL(url);
      toast("Cannot decode this film. Try H.264 MP4.");
    };
    v.onloadedmetadata = () => {
      const d = v.duration;
      if (!Number.isFinite(d) || d <= 0 || !v.videoWidth) {
        v.onerror();
        return;
      }
      if (
        p.chapters.at(-1).start >= d &&
        JSON.stringify(p.chapters) !== JSON.stringify(D.chapters) &&
        !confirm(
          "This film ends before your last chapter starts. Scale all cuts proportionally? Cancel to keep the current film.",
        )
      ) {
        URL.revokeObjectURL(url);
        return;
      }
      if (videoURL) URL.revokeObjectURL(videoURL);
      videoURL = url;
      if (!$("bg").querySelector("[value=video]")) $("bg").add(new Option("Local film", "video"));
      $("bg").value = "video";
      videoSize = v.videoWidth + ":" + v.videoHeight;
      if (!$("aspect").querySelector('[value="' + videoSize + '"]'))
        $("aspect").add(new Option(videoSize, videoSize));
      aspect = videoSize;
      film.onloadedmetadata = () => {
        film.currentTime = 0;
        paint();
      };
      film.src = url;
      film.playbackRate = parseFloat($("rate").value);
      t = 0;
      const changed = p.duration !== d;
      update((o) => {
        if (
          changed &&
          (o.chapters.at(-1).start >= d || JSON.stringify(o.chapters) === JSON.stringify(D.chapters))
        ) {
          o.chapters = o.chapters.map((ch) => ({ ...ch, start: (ch.start * d) / o.duration }));
          toast("Cuts scaled to fit. Import your timeline to replace them.");
        } else toast("Cuts preserved. Check the duration.");
        o.duration = d;
      });
    };
    v.src = url;
  });
  const textOf = (o) => o.chapters.map((ch) => F.timecode(ch.start, true) + " " + ch.title).join("\n");
  let draftEvidence = null;
  $("batch").onclick = () => {
    stop();
    draftEvidence = null;
    $("raw").value = textOf(p);
    $("batchDuration").value = F.timecode(p.duration, true);
    $("importError").textContent = "";
    $("pasteBox").showModal();
  };
  $("readText").onclick = () => $("textFile").click();
  inputFile("textFile", async (f) => {
    $("raw").value = await f.text();
    $("importError").textContent = "";
    if ($("raw").value.includes("-->") && !videoURL) {
      const cues = F.cues($("raw").value);
      $("batchDuration").value = F.timecode(
        cues.reduce((m, x) => Math.max(m, x.end), 0),
        true,
      );
      $("importError").textContent = "Duration set to the last cue. Check against the actual ending.";
    }
  });
  $("draft").onclick = () => {
    try {
      const a = F.cues($("raw").value),
        end = a.reduce((m, x) => Math.max(m, x.end), 0);
      let d = F.seconds($("batchDuration").value);
      if (end > d + 0.001) {
        if (videoURL) throw Error("Captions extend past the film. Check timestamps.");
        d = end;
        $("batchDuration").value = F.timecode(d, true);
      }
      const result = F.suggest(a, d, +$("target").value);
      draftEvidence = result;
      $("raw").value = textOf({ chapters: result });
      $("importError").textContent =
        "Drafted " + result.length + " chapters. Check the extracted titles, cuts and ending.";
    } catch (e) {
      $("importError").textContent = e.message;
    }
  };
  $("apply").onclick = () => {
    try {
      const d = F.seconds($("batchDuration").value),
        list = F.parse($("raw").value, d);
      const source = draftEvidence || p.chapters,
        matched = new Set();
      // Reconnect uniquely named rows first, then unchanged timestamps for a renamed chapter.
      for (const key of ["title", "start"]) {
        for (const ch of list) {
          if (matched.has(ch)) continue;
          const equals = (x) =>
            key === "title" ? x.title === ch.title : F.timecode(x.start, true) === F.timecode(ch.start, true);
          if (list.filter(equals).length !== 1) continue;
          const picks = source.filter((x) => !matched.has(x) && equals(x));
          if (picks.length === 1) {
            const from = picks[0],
              { title, start } = ch;
            Object.assign(ch, from, { title, start });
            matched.add(ch);
            matched.add(from);
          }
        }
      }
      update((o) => {
        o.duration = d;
        o.chapters = list;
      });
      $("pasteBox").close();
      seek(0);
    } catch (e) {
      $("importError").textContent = e.message;
    }
  };
  $("load").onclick = () => $("projectFile").click();
  inputFile("projectFile", async (f) => {
    const o = JSON.parse(await f.text());
    F.validate(o.chapters, o.duration);
    const next = { ...copy(F.demo), ...o };
    if (!Object.hasOwn(o, "compact") && o.version === 1) next.compact = "plain";
    for (const [k, list] of Object.entries({
      compact: ["auto", "plain", "han", "kanji", "emoji"],
      language: ["mixed", "zh-Hant", "ja", "en"],
      type: options,
      palette: palettes,
      position: ["top", "bottom"],
      layout: ["time", "equal", "text"],
      font: ["sans", "serif", "mono"],
      labels: ["auto", "current", "none"],
    }))
      if (!list.includes(next[k])) throw Error("Unsupported setting · " + k);
    for (const k of ranges)
      if (!Number.isFinite(next[k]) || next[k] < +$(k).min || next[k] > +$(k).max)
        throw Error("Setting out of range · " + k);
    stop();
    stash();
    p = next;
    t = 0;
    if (/^\d+(?:\.\d+)?:\d+(?:\.\d+)?$/.test(o.aspect || "")) {
      const [x, y] = o.aspect.split(":").map(Number);
      if (x / y >= 0.2 && x / y <= 5) {
        aspect = o.aspect;
        if (![...$("aspect").options].some((el) => el.value === aspect))
          $("aspect").add(new Option(aspect, aspect));
      }
    }
    if (!film.hidden && (aspect !== videoSize || Math.abs(film.duration - p.duration) > 0.05))
      $("bg").value = "check";
    sync();
    toast("Project opened");
  });
  function save(data, file, mime) {
    const url = URL.createObjectURL(data instanceof Blob ? data : new Blob([data], { type: mime })),
      a = document.createElement("a");
    a.href = url;
    a.download = file;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  }
  $("save").onclick = $("json").onclick = () =>
    save(JSON.stringify({ ...p, aspect }, null, 2), "progress-bard.json", "application/json");
  $("txt").onclick = () => save(textOf(p) + "\n", "chapters.txt", "text/plain;charset=utf-8");
  function res() {
    return $("res").value.split("x").map(Number);
  }
  function report() {
    const fps = +$("fps").value;
    $("renderNotice").textContent =
      F.styles[p.type] +
      " · " +
      F.timecode(p.duration, true) +
      " · " +
      Math.ceil(p.duration * fps - 1e-7).toLocaleString() +
      " frames · QuickTime Animation / ARGB" +
      (!film.hidden && Math.abs(film.duration - p.duration) > 0.04 ? " · Check duration mismatch" : "");
  }
  $("fps").onchange = report;
  $("export").onclick = () => {
    stop();
    $("res").replaceChildren();
    for (const side of [1280, 1920, 2560, 3840]) {
      const [w, h] = dimensions(side);
      if (w * h <= 9e6) $("res").add(new Option(w + " × " + h, w + "x" + h, false, side === 1920));
    }
    if (
      !film.hidden &&
      film.videoWidth > 0 &&
      film.videoWidth <= 4096 &&
      film.videoHeight <= 4096 &&
      film.videoWidth * film.videoHeight <= 9e6
    )
      $("res").add(
        new Option(
          "Source " + film.videoWidth + " × " + film.videoHeight,
          film.videoWidth + "x" + film.videoHeight,
          false,
          true,
        ),
      );
    report();
    $("exportError").textContent = "";
    $("exportBox").showModal();
  };
  $("sheet").onclick = () => {
    const sheet = document.createElement("canvas");
    F.sheet(sheet, { ...p, aspect }, t);
    sheet.toBlob((blob) => save(blob, "progress-bard-styles.png"));
  };
  $("png").onclick = () => {
    const can = document.createElement("canvas");
    F.render(can, p, t, ...res());
    can.toBlob((blob) =>
      blob ? save(blob, "progress-bard-frame.png") : ($("exportError").textContent = "Export failed"),
    );
  };
  $("mov").onclick = async () => {
    if (busy) return;
    busy = true;
    cancelled = false;
    const [width, height] = res(),
      fps = +$("fps").value,
      project = copy(p);
    $("files").hidden = true;
    $("progressBox").hidden = false;
    $("exportError").textContent = "";
    $("res").disabled = $("fps").disabled = true;
    try {
      const blob = await window.makeMOV({
        width,
        height,
        fps,
        duration: p.duration,
        draw: (canvas, s) => F.render(canvas, project, s, width, height),
        onProgress: (v) => {
          $("progress").value = v;
          $("status").textContent = "Rendering " + Math.round(v * 100) + "%";
        },
        cancelled: () => cancelled,
      });
      save(blob, "progress-bard-" + p.type + ".mov");
      $("renderNotice").textContent = "Alpha MOV rendered · " + (blob.size / 1048576).toFixed(2) + " MiB";
    } catch (e) {
      $("exportError").textContent = e.message;
    } finally {
      busy = false;
      $("files").hidden = false;
      $("progressBox").hidden = true;
      $("res").disabled = $("fps").disabled = false;
    }
  };
  $("cancel").onclick = () => (cancelled = true);
  $("exportBox").oncancel = (e) => {
    if (busy) {
      e.preventDefault();
      cancelled = true;
    }
  };
  document
    .querySelectorAll("[data-close]")
    .forEach((b) => (b.onclick = () => (busy ? (cancelled = true) : b.closest("dialog").close())));
  document.fonts?.addEventListener("loadingdone", () => {
    F.clearLayout(c);
    paint();
    cards();
  });
  sync();
})();
