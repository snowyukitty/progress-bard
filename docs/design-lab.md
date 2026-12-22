# The design lab

## A small thing with two jobs

A small mark can remind you about a chapter you already recognize. A title can teach you what a chapter means for the first time. Treating them as different objects lets the strip grow dense without destroying the reader's way back to the original idea.

In the train fixture, the editorial title *The last ferry* stays in English. A Traditional Chinese reading can use 渡輪. The Japanese cue 船 evokes a vessel. The emoji ⛴️ preserves the silhouette. All three lose the word *last*. The current title therefore stays visible in the expanded area. When losing that qualifier would change the nature of an instruction, turn on literal mode.

A different example is a battery comparison. Charging and discharging both suggest 🔋. The direction is the point. Use 充 and 放 with a clear title or draw opposite arrows inside the same original battery silhouette. Preserve the numerical value and the units. For a Japanese craft film, a pair of scissors might mean cutting paper, trimming a book block or editing a film. Establish meaning in the story before using it as shorthand.

## Three treatments and one new program

- **Folio** uses a warm paper register, thin printed rules, a vermilion block and a small bookmark that rides the real playhead. The highlighted cell indicates which chapter is active. The narrow line shows progress inside it. In early review a line crossed the glyph. We shortened it to a small edge marker.
- **Tide** uses a dark marine ground. The moving point lifts and falls between stationary chapter marks. A tiny reflection lives outside the reading line. Reduced motion removes the lift and ripple offset.
- **Signal** compresses the visual rhythm of unsorted observations into a row of narrow ticks. Passed marks settle into order. The visible cursor remains tied to time. The graphic is decorative and makes no claim to measure a physical signal.
- **The last crossing** is an independent program written for the supplied train clip. At 00:00 the eye sees the repeated piers. At about 00:10 the lit train crosses their rhythm near the center. By 00:22 the posts and cable line still provide a calm visual reference. Each chapter becomes an arch with a catenary above it. A small red car moves on a linear clock. The backdrop of the rail stays low, below the filmed train. We removed a disconnected antenna and gave the cursor two wheels after inspecting the first pass. The timecoded chapter names in this short synthetic fixture are editorial examples, not observations about what appears on screen.

The creative author wrote the example programs during development. A held-out experiment, where a local agent writes a scene for a film it has never seen, remains future work.

## Compact label contract

```json
{
  "id": "power-out",
  "start": 31.75,
  "title": "Discharging under load",
  "short": "Discharge",
  "han": "放",
  "kanji": "放電",
  "emoji": "",
  "literal": false
}
```

Only title and start are required per chapter. Use UTF-8. Full titles stay in the project and text export. The small example dictionary matches whole titles after normalization. Blank alternatives suppress lookup. Supplied strings have priority over dictionary entries. Emoji candidates consist of one grapheme. Emoji detection checks segmentation, not a full list of recommended emoji. A literal chapter restricts the compact display to full text, an index or an unlabelled tick. Keep a separate editorial check for negation, evidence, repeated subjects and cultural meaning.

The five policies are auto, plain, han, kanji and emoji. A policy expresses preference. Width and adjacent conflicts can override it. A language hint of zh-Hant, ja or en restricts which Hanzi or kanji fields are eligible, while mixed permits both. It does not translate an existing title. Choosing a specific Hanzi or kanji preference in the Studio initially allows mixed alternatives. Use the Scripts selector to narrow the alternatives. Individual color choices affect treatments that use per-chapter color. Folio, Tide and Signal each use a dedicated palette.

## Optimizing a whole line

The engine first computes screen intervals from actual durations, equal shares or measured title weighting. It then measures candidate strings with the selected fonts. A candidate must fit both advance width and centered horizontal ink extent with a reserved margin. No letter-count approximation controls the final width. Plans are cached per canvas and invalidated when the relevant input changes. Scores are editorial heuristics. They have not been fit to viewer data.

Each chapter is a layer of a small directed acyclic graph. A path selects one candidate per chapter. For each candidate, retain the highest prior path score plus its own preference, less a penalty for an identical neighboring mark on different titles and a smaller penalty for unnecessary switching of label kinds. Backtracking gives a stable plan. Computation takes O(nk²) for n chapters and at most k alternatives. Different scripts that happen to resemble each other are still a manual review task.

This use of stable positions draws on [Been, Daiches and Yap, Dynamic Map Labeling](https://doi.org/10.1109/TVCG.2006.136) and [Temporal Map Labeling](https://arxiv.org/abs/1609.06327). Their work addresses cartographic labels. The chapter-specific objective, scoring and density trigger here are original engineering choices. See also the [label evidence](label-research.md) and [Unicode segmentation](https://www.unicode.org/reports/tr29/).

### When no useful label can fit

The [capacity test](measurements.json) uses evenly spaced repeats of the 16 railway cues. It holds the Folio scale at 116%. These are cells in the global track, evaluated in Chromium on this machine.

| Chapters at 1920 × 1080 | Plain | Auto with both scripts |
| --- | --- | --- |
| 16 | 7 short words and 9 numbers | 7 short words and 9 Hanzi |
| 32 | 9 numbers and 23 ticks | 26 Hanzi, 4 kanji, 1 number and 1 tick |
| 48 | 48 ticks | 48 ticks |
| 96 | 96 ticks | 96 ticks |

This failure motivated a second scale. In the three new treatments with adaptive labels, when at least 35% of six or more chapters become ticks, the global track keeps its original clock. A separate focus area expands a stable group of five chapters, or three when space is restricted. It changes groups only at the corresponding boundary. At 45.1 seconds in [the bindery](../examples/bindery.json), the full title is *Wax the thread*. Positions 21–25 display 線, 量線, 蠟, 針, 起針. The reading position remains fixed and the current mark is highlighted. The display does not merge or move any cuts.

For very rapid chapters even the local title may change too often. A future direction is an explicitly approved hierarchy with a stable parent subject and transient subchapter ticks. Test reading time before adopting a threshold. Avoid silently suppressing meaningful cuts or making a short event look longer.

## Experiments worth pursuing

1. **A continuous shadow.** A landmark's shadow can measure the passage of a day. Keep the foot of the shadow tied to time. Check how much contrast is left over bright skies.
2. **Counterpoint.** For a debate, one shared baseline and two restrained margins can expose the structure of claim and reply. Verify attribution. Never encode a stance solely by color.
3. **An unfinished stitch.** In a binding tutorial, each section passes a thread to the next. Only the active stitch moves. The end knot marks the actual last frame.
4. **Find the quietest arrangement.** Compare static anchors with shot-based proposals. Let subtitles, diagrams and negative space constrain the available area. Measure occupation over time rather than optimizing a single beautiful still.
5. **The surprise test.** Swap two programs between films with identical cuts. Ask a viewer which belongs where, which chapter is active, what comes next and why. Log confusion and delight separately.

A program earns its place when the viewer sees the film more clearly. A strong editor may choose almost no ornament.
