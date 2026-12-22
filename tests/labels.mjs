// Run with node tests/labels.mjs. No packages required.
import C from "../progress-bard.mjs";
import assert from "node:assert/strict";
const starts = [0, 3, 5, 9, 12, 16, 20, 25, 31, 39, 45, 52, 64, 72, 75, 79, 83, 91, 95, 99, 105, 110, 116];
const titles =
  "今天先看鏡頭|焦段影響視野|把鏡頭放上腳架|固定焦距|接下來，改變光圈|光圈優先模式|光圈和光線|光圈和景深|光圈數值|如何控制光圈|縮小光圈|光圈與散景|光圈的樣片|光圈測試的結果|最後，我們來看快門|快門時間|快門越快越清楚|慢速快門與水流|快門的設定|快門與影像風格|快門的練習|快門與腳架|以上就是快門測試".split(
    "|",
  );
const cues = starts.map((start, i) => ({ start, end: start + 1.5, title: titles[i] }));
assert.deepEqual(
  C.suggest(cues, 120, 3).map((c) => c.start),
  [0, 12, 75],
);
assert.equal(C.suggest(cues, 120, 3).at(-1).cueRange[1], starts.length);
for (const e of ["👩🏽‍💻", "👨‍👧‍👦", "🏳️‍🌈", "🇯🇵", "☀️", "é"]) assert.equal(C.graphemes(e).length, 1);
const cost = (s) => C.graphemes(s).length * 20;
const cs = [
  { title: "Charge the device", han: "充", emoji: "🔋" },
  { title: "Discharge the device", han: "放", emoji: "🔋" },
];
const plan = (opts, widths, mode = "auto", lang = "mixed") => C.compactPlan(opts, widths, cost, mode, lang);
assert.deepEqual(
  plan(cs, [20, 20], "han").map((x) => x.text),
  ["充", "放"],
);
assert.notEqual(...plan(cs, [20, 20], "emoji").map((x) => x.text));
assert(plan(cs, [20, 20], "han", "en").every((p) => p.kind !== "han"));
assert.equal(plan([{ title: "Performance" }], [40], "han")[0].text, "效能");
assert.equal(plan([{ title: "Station" }], [20], "kanji", "ja")[0].text, "駅");
assert.equal(plan([{ title: "A technical note", emoji: "👩🏽‍💻" }], [22], "emoji")[0].text, "👩🏽‍💻");
assert.equal(plan([{ title: "A technical note", emoji: "☔🎬" }], [45], "emoji")[0].kind, "index");
assert.equal(
  plan([{ title: "A fact you must not hide", literal: true, han: "事", short: "Fact" }], [90], "han")[0].kind,
  "index",
);
assert.equal(plan(cs, [1, 1])[0].kind, "tick");
assert.equal(C.alternatives({ title: "Results", han: "" }).han, "");
assert.equal(C.alternatives({ title: "No results yet" }).han, undefined);
assert.equal(C.activeAt(C.dense, 1.39999), 0);
assert.equal(C.activeAt(C.dense, 1.4), 1);
assert.equal(C.activeAt(C.dense, 24), 15);
// Independently enumerate a small candidate set to check global rather than greedy optimization.
const small = [
  { title: "Long initial", emoji: "🚉", short: "A" },
  { title: "Second topic", emoji: "🚉" },
  { title: "Next subject", emoji: "🔋", short: "F" },
];
const answer = plan(small, [20, 20, 20], "emoji").map((o) => o.text);
assert.deepEqual(answer, ["A", "🚉", "🔋"]);
console.log(
  "PASS   bilingual marks, ambiguity, literal controls, graphemes, clock, subtitle cuts and lookahead",
);
