# Progress Bard • Per-film commissions

This local tool turns a finished film and its exact chapter map into a visual brief. An author can then write new geometry, typography and motion in an editable scene file. A fixed interpreter validates the scene and renders it at any time. No style registry or model is involved in replay. This is a file-based handoff. Starting an authoring agent remains the operator’s choice.

## Run from the project root

Use Python 3.10 or newer, Pillow 10.1 or newer and FFmpeg with FFprobe on PATH. Proof movies use libx264. Supply an installed scalable TTF or TTC for the film’s language. If the default glyphs look wrong, use the same `--font "/path/to/font.ttc" --face 3` on each review and render command. The face index depends on the font. A missing glyph may be displayed as an empty square. Check each character visually, particularly emoji and CJK variants.

```sh
python -m pip install "Pillow>=10.1" regex numpy
python commission/bard.py prepare cut.mp4 chapters.json -o take-01 --captions cut.srt --notes direction.txt --samples 36
```

Only the video, project and new output folder are required. A chapter project uses seconds. All strings are UTF-8.

```json
{
  "duration": 96.5,
  "reducedMotion": false,
  "chapters": [
    {"start":0,"title":"Where the river starts","short":"Source","han":"源","kanji":"源","emoji":"💧"},
    {"start":31.5,"title":"Under the bridge","short":"Bridge","han":"橋","kanji":"橋","emoji":"🌉"}
  ]
}
```

The first chapter begins at zero. Subsequent starts must increase and fall before the end. Every title is required. Compact fields are optional and preserved literally. The project must match the cut to about a frame. There is no silent retiming. Use the studio to draft chapters from SRT or VTT if needed. Here, captions provide context only.

### Commission an independent design

Open the new folder in an authorized local coding agent, or edit scene files by hand. Supply access to the toolkit and, where appropriate, the original movie. Use this brief with Claude Code, Codex, Gemini CLI, Grok or another worker the operator has chosen.

> Read take-01/AUTHOR.md and take-01/LANGUAGE.md. Use the local commission tools from this repository. Inspect the supplied film evidence, then carry this edit from two independently authored scene programs through comparison, revision, selection and verified export. Keep the creative decisions in the job folder and preserve the original. Do not send private material to any external service.

The CLI itself never contacts a model or a provider. A third-party coding tool may transmit context to its own service. Check the operator’s authorization before granting access. For fully offline work, use a genuinely local worker or author the JSON manually. Sharing the job exposes source frames, notes, titles and caption text.

The job contains a hashed source manifest, project snapshot, indexed PNGs, compact contact sheets and the author brief. Caption cues and notes appear only when supplied. Sample times cover the opening, middle, tail, adjacent sides of selected chapter transitions and sustained intervals. Increase the sample count from 24 up to 96 for many chapters. The schedule is sparse. It omits audio and cannot prove that a face or subtitle stays unobscured throughout. Requested seeks may differ from actual frame timestamps, particularly with variable frame rates. Consult the original for editorial decisions. The source movie stays in place.

### Compare and deliver

Replace the names below with the two original programs and the revised winner. The example `commission/tide.json` can exercise the whole pipeline before a worker is connected.

```sh
python commission/bard.py review take-01 take-01/current-a.json -o take-01/review-a
python commission/bard.py review take-01 take-01/current-b.json -o take-01/review-b
python commission/bard.py render take-01 take-01/current-a.json -o take-01/cut-a.mp4 --video cut.mp4 --size 960x540 --at 30 --length 3
python commission/bard.py render take-01 take-01/current-b.json -o take-01/cut-b.mp4 --video cut.mp4 --size 960x540 --at 30 --length 3
python commission/bard.py review take-01 take-01/chosen.json -o take-01/review-final
python commission/bard.py render take-01 take-01/review-final/scene.json -o take-01/master.mov
python commission/bard.py render take-01 take-01/review-final/scene.json -o take-01/at-cut.png --at 31.5
```

### Every take must be a progress bar

`python commission/contract.py JOB SCENE [--json report.json]` renders the transparent overlay and checks five things from the pixels alone: P1 a track spanning half the frame stays visible; P2 its played part grows from the start and its front sits at t/d at 48 samples (within the larger of 2 px and 1 % of width); P3 every boundary at least 3 px from its neighbours is visible at its true place; P4 the display away from the track changes on each chapter's first frame and the new chapter's marks are present within two frames; P5 the track is at least 2 px thick at 390 px wide. It does not judge type legibility over footage or whether a viewer understands the bar. `deliver` runs it, writes `progress-contract.txt`, records it in the receipt and fails unless it passes or you pass `--allow-non-bar`. Requires numpy. `commission/test_contract.py` keeps a passing bar and five ways of failing.

`commission/baseline/edge-rail.json` is the host's own bar and the floor a commission should beat. It is ordinary version 2 scene JSON; `scripts/edge_rail.py` writes it.

### Watch, adjust and deliver without editing formulas

The desk is one offline HTML page. It plays the original film with every take drawn live on top, so you can judge motion at normal speed before encoding anything.

```sh
python commission/bard.py desk take-01 take-01/current-a.json take-01/current-b.json -o take-01/desk.html --video cut.mp4
python commission/bard.py deliver take-01 take-01/chosen-r2.json -o take-01/delivery --video cut.mp4
```

Open desk.html in Chrome or Edge. Switch takes with 1–9 and compare two side by side with C; Blind hides their names and shuffles the order. Step frames with the arrow keys, jump between chapters with [ and ], and press L to loop the nearest cut at normal speed. Each chapter row has −1f, start and +1f buttons for boundary checks. View offers the film, the sampled frames, black, white, an alpha checkerboard, grayscale and a 390 px phone width. When the film path does not resolve, choose the file; the sampled frames stand in meanwhile.

The Controls panel shows the knobs the author declared, plus two host switches every take has: overlay opacity and reduced motion. Reserve lets you drag a rectangle over a face, subtitle area or logo; the host keeps it fully transparent in every render. Save revision writes a new scene file with your values, regions, a note and the parent's hash. The original stays untouched. Timing and titles stay locked.

The desk previews with the browser's canvas and the same font by name. It is a preview. The master comes from the Python host, and `deliver` checks it: it writes the review sheets, the full transparent master, a terminal still, an optional silent proof, and a receipt. The receipt records the decoded master compared byte for byte with independent renders at the first and last frame, at every chapter start with the frames either side, and at three seeded random seeks. Delivery exits with an error when any check fails.

Review files include a saved scene, color and grayscale contact sheets over the source, selected black and white mattes, isolated transparent samples and an audit of frame coverage, clipping risks, empty labels, font identity, expression errors and RGBA hashes. Resolve warnings visually. Low ink coverage alone cannot prove legibility. The MP4 proof is silent, uses even dimensions, preserves source aspect ratio and verifies the source hash. Choose a time inside the film for each command. A MOV master uses QuickTime Animation with 32-bit ARGB. Place it at the beginning of the original cut on a separate track, unscaled and at original speed. Some editors may require transcoding. PNG stills and MOV masters can render without access to the original.

The default size and frame rate come from the source. Pass `--size 1920x1080 --fps 30000/1001` to override. Frames are sampled at `at + i / fps` up to the requested end, with a tolerance of a ten-millionth of a frame. The last frame may precede 100%. A still at the full duration shows the terminal state. Renders use constant frame rates. For variable-rate sources, select the timeline rate of the editing project and inspect the final cut. Aim for ordinary square-pixel video. Anamorphic, interlaced and HDR workflows need additional conformance checks.

Each output path must be new. The writer stages results in the same parent folder and retains previous revisions on errors. Render the saved revision again with the same font bytes, face, interpreter and Pillow version to compare pixels. Run `python -B commission/test_bard.py` for an isolated fixture round trip, boundary seeks, input rejection, alpha verification and sample planning. The tests make no model calls.

## Scene language

Author UTF-8 JSON. Version 1 is described first; version 2 adds creator controls and is described after the limits. Draw order follows the layer array. Every layer paints an independent transparent surface. Layers composite from first to last. In version 1, a mark inside a layer replaces the pixels beneath it within that layer: a translucent repeat punches through an opaque one. In version 2, marks inside a layer blend over each other as well. The canvas covers a horizontal band relative to the chosen edge. Coordinates are in thousandths of **frame width**. Left is 0, right is 1000. Positive y points down from the top of the band. The actual band height H is clipped to the movie. Outside pixels remain transparent. Larger bands can accommodate vertical drawings. This minimal sketch is executable.

```json
{
  "version":1, "edge":"top", "band":110,
  "layers":[
    {"draw":"curve", "samples":96, "x":"35+930*s*p",
     "y":"44+(1-quiet)*4*sin(s*30-t)*s", "weight":2.5, "color":"#81DBC7"},
    {"draw":"ellipse", "each":"chapter", "x":"32+930*left", "y":41, "w":6, "h":6,
     "color":"#FFF2DE", "opacity":"0.45+0.55*(p>=left)"},
    {"draw":"text", "field":"label", "x":35, "y":74, "align":"left",
     "size":20, "maxWidth":920, "color":"#FFF2DE"}
  ]
}
```

The root accepts version 1, optional name and note, edge top or bottom, band 8–2000, and layers. Defaults are bottom and 150. The interpreter ignores browser style IDs and does not infer creative locks from unrelated host fields. Apply explicit notes in the program and verify them on film.

| Drawing operation | Geometry |
| --- | --- |
| box | x, y, w, h and optional radius. The origin is the upper left. |
| ellipse | x, y, w, h define the bounding box. |
| line | points as an array of 2–96 pairs. Optional weight defaults to 1. |
| polygon | points as an array of 3–96 pairs. The shape closes automatically. |
| curve | x and y expressions sampled at s from 0 to 1. Optional samples 2–512, default 60. Optional weight. |
| text | x, y, size, field or literal, optional maxWidth and align. Vertical alignment is centered. Horizontal options are left, center and right. |

Text fields are title, short, label, han, kanji, emoji, number, percent, bar and fit. A chapter's optional bar is a short plain phrase written for the bar itself. Fit writes the first of bar, title, short, emoji and number that fits maxWidth, and nothing (without a warning) when none fits: use it for names written inside a segment. An optional order, a list drawn from bar, title, short, emoji and number, sets which candidates fit tries and in what order; ["bar","title","short"] keeps a strip to words and leaves a too-narrow segment blank. Any layer may add clipLeft and clipRight (formulas in x units): each mark is then drawn only between them, so a name can change colour exactly where the played fill passes under it. The default label uses short and then title. The number is one-based. Other missing fields are skipped with review warnings. Literal text is limited to 80 characters. Keep labels short enough to avoid truncation. Use an explicit maxWidth for narrow slots. The optional regex package keeps extended grapheme clusters intact when adding an ellipsis. Without it, the renderer shortens only simple ASCII and Han text. It omits other overlong strings and adds a warning. Separate a full active label from dense markings where possible.

Each layer accepts color as a six-digit hex string or an array cycled by repetition index. Default white. Opacity clamps to 0–1. An optional numeric when suppresses the mark at zero. Set each to a positive integer or the string chapter. Default 1. Define local variables with a let object. They run in insertion order for every repetition before when. Each name must start with a lowercase ASCII letter, be unique in its layer and contain at most 24 letters, digits or underscores. Built-ins are reserved. Only curve coordinates can reference s.

| Expression names | Meaning |
| --- | --- |
| W, H, pi, tau | Width 1000, actual band height, π and 2π |
| t, d, p | Time in seconds, duration and overall progress |
| k, m, elapsed, q | Zero-based active chapter index, chapter count, elapsed chapter seconds and local progress |
| a, b, left, right | Item start and end in seconds and normalized film fractions |
| u, active | Clamped item progress and whether this item is current |
| i, count, r | Zero-based repetition index, count and index divided by count minus one, or zero for a single item |
| quiet | 1 for a project requesting reduced motion, otherwise 0. Scale decorative movement accordingly. |

With each set to chapter, the item is the chapter being drawn. Otherwise the item is the currently active chapter. Chapter intervals include the start and exclude the end. Exactly at film end the final chapter remains active.

Numbers and single-line formulas are valid for geometry, opacity, when and local variables. Use parentheses, unary signs, arithmetic `+ - * / %` and individual comparisons `== != < > <= >=` returning zero or one. Functions are `sin`, `cos`, `sqrt`, `abs`, `floor`, `ceil`, `clip(x)` to 0–1, `ease(x)` for cubic smoothstep, `min(a,b)`, `max(a,b)`, `atan2(y,x)` and linear `mix(a,b,t)`. Angles use radians. There is no mutable or random state. Negative square roots and zero divisors fail with a layer and timestamp. Use a nonzero denominator even in a term multiplied by zero.

The scene interpreter accepts only the listed operations. It cannot import code, fetch assets, use host functions or discover files. Authoring tools run separately and should have only the access granted by the operator. Source movies and fonts should be trusted local assets. The runtime relies on the installed FFmpeg and Pillow decoders.

Limits include 128,000 bytes of scene JSON, 64 layers, 500 chapters, 1,600 repeated marks, 200 text marks, 9,000 polyline or polygon vertices and 250,000 estimated expression tree nodes per frame. A formula is limited to 256 characters and 88 syntax nodes. Magnitude is capped at 100 million, coordinates at ±3,000 units, line weight at 60 units and fonts at 100 units or 512 raster pixels. The exporter accepts 16–4096 pixels per dimension, up to 9 megapixels and 500,000 frames per invocation. Use short proofs for iteration.

## Version 2: controls a creator can change

Set `"version": 2` to use any of the following root keys. A version 1 scene keeps rendering exactly as before.

| Key | Meaning |
| --- | --- |
| controls | Up to 16 named knobs that the author designs and a creator adjusts on the desk, without touching formulas. |
| reserve | Up to 8 regions, each `{"x","y","w","h","label"}` in fractions of the whole frame. The host clears every pixel inside them after drawing. |
| opacity | 0–1. Scales the whole overlay. |
| reducedMotion | true forces `quiet` to 1, whatever the project says. |
| revision | Lineage written by the desk: number, parent path, parent_sha256, note, by, at. Ignored by the renderer. |

A control has `type`, `label`, `value` and an optional one-line `help`.

```json
"controls": {
  "motion": {"type":"number", "label":"Motion", "value":1, "min":0, "max":1, "step":0.05, "help":"How far the swell travels"},
  "marks":  {"type":"choice", "label":"Chapter marks", "value":"short", "options":["short","emoji","number"]},
  "place":  {"type":"choice", "label":"Edge", "value":"bottom", "options":["bottom","top"]},
  "ink":    {"type":"color",  "label":"Accent", "value":"#F0B46A"}
}
```

A number control is a name in every expression, like `t`. A choice control is also a name, holding the zero-based index of its value, so `"when":"marks==1"` works. Use `"field":"@marks"` when every option is a text field, `"edge":"@place"` when the options are top and bottom, and `"color":"@ink"` (also inside a colour array) for a colour control. Names follow the let rules and must not repeat built-ins.

Design controls as real degrees of freedom of your idea, not as a parameter dump. Two to six is usually right. Each should produce a visible, safe result anywhere in its range, and the default must be your recommended state.

Version 2 also draws colour emoji. Emoji graphemes in a text mark come from a colour emoji face (Segoe UI Emoji on Windows, Apple Color Emoji, or Noto Color Emoji; override with `--emoji-font`), and everything else from the operator font. Opacity applies to both. Width fitting measures the mixed run. Arrows, bullets and geometric symbols such as → • ▲ ● stay in the operator font.
