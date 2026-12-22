# Progress Bard · Local export

Render the same timeline through the editor, a local Chromium session or Node.js. Both command-line paths use the engine embedded in the bundled `index.html`. Keep that file next to the `cli/` directory. Run commands from the `progress-bard` project root.

## Preview a chapter bar

Use Python 3.10 or later. On Windows you can substitute `py` for `python`. Install Chromium once, then render offline. If you already have Chromium, skip the second command and pass `--browser "/path/to/chromium"`.

```sh
python -m pip install playwright
python -m playwright install chromium
python cli/render.py --at 8 --style cat -o out/preview.png
python cli/render.py --dense --compact han --at 8 -o out/dense.png
```

The first PNG uses the 24-second demo. The second uses the 16-chapter multilingual example. Both contain just the transparent overlay. For consistent typography, install the same fonts on the preview and export machines. Good starting points are Noto Sans and Noto Serif CJK TC and JP, plus a color emoji font. Verify the final glyphs visually, especially emoji sequences.

## Prepare a timeline

Supply a JSON project from the editor, a UTF-8 chapter list, or SRT or WebVTT captions. The first chapter must start at zero. Start times increase strictly and must precede the end. Up to 500 chapters fit in one project.

An example `chapters.txt` follows.

```text
00:00 Prologue
00:03 Coastline
00:07 Chasing dusk
00:12 Empty station
00:17 Old town
00:21 Homeward
```

```sh
python cli/render.py chapters.txt --duration 24 --style rail -o out/trip.json
python cli/render.py out/trip.json --at 8.5 --size 1920x1080 -o out/trip.png
python cli/render.py captions.srt --duration 521.75 --count 8 -o out/draft.json
```

TXT, SRT and VTT inputs need the full running time in seconds. A direct MP4 composite can read it from `-i SOURCE`. For captions, `--count` is a target from 1 through 40, default 6. The local draft uses pauses, transitions and vocabulary changes between cues. Check the proposed titles, timestamps and source excerpts in `evidence` before rendering the master.

## Design for short chapters

Keep the complete chapter name in `title`. Supply intentional alternatives in `short`, `han`, `kanji` and `emoji`. These fields remain in the project when switching policies. For example, the following entry has separate labels for a station in Traditional Chinese and Japanese.

```json
{
  "duration": 12,
  "type": "folio",
  "compact": "auto",
  "language": "mixed",
  "chapters": [
    {"start": 0, "title": "Waiting at the station", "short": "Station", "han": "車站", "kanji": "駅", "emoji": "🚉"},
    {"start": 0.7, "title": "Homeward", "short": "Home", "han": "歸", "kanji": "帰", "emoji": "🏠"}
  ]
}
```

| Option | What it controls |
| --- | --- |
| `--compact auto` | Prefer full titles, then consider shorter labels when space is tight. |
| `--compact han` or `--compact kanji` | Prefer the corresponding curated alternatives where the language permits them. |
| `--compact emoji` | Try the emoji field first. A different label can win if the symbol is too wide or collides with its neighbor. |
| `--compact plain` | Use titles and short text. Narrow slots can fall back to chapter numbers or ticks. |
| `--language mixed` | Allow both Hanzi and kanji alternatives. This is the default when the project omits a language. |
| `--language zh-Hant`, `ja` or `en` | Permit only the matching Hanzi or kanji alternatives, or neither for English. Titles and short text remain as authored. |
| `--layout time`, `equal` or `text` | Size segments by duration, equal shares or measured title width. Use `time` for linear timeline progress. |
| `--labels auto`, `current` or `none` | Show the normal label set, the current label or no chapter titles. |
| `--position top` or `bottom` | Anchor the overlay to the chosen edge. |
| `--reduced-motion` or `--no-reduced-motion` | Override the project's motion preference. |

A small built-in dictionary supplies alternatives for exact matches. An explicit field wins over the dictionary. An empty string suppresses that alternative. Language selection does not translate titles. The renderer measures available space and considers adjacent chapters together. Styles focused on a single full title, such as `news`, `line` and `ring`, skip the per-segment label plan.

## Compare variants in one session

```sh
python cli/variants.py --dense --only folio signal tide --compare-compact han kanji emoji --at 8 --manifest --out out/labels
python cli/variants.py out/trip.json --only blocks rail --at-chapters --match --out out/boundaries
python cli/variants.py chapters.txt --duration 24 --format json --out out/editable
```

The first command creates nine transparent PNGs and a manifest. The second renders each chapter boundary in two styles using the original colors and font. The third saves an editable project for every style. A batch opens one renderer and stages the outputs before publishing them to a new or empty folder. Standard output lists the generated variant paths, one per line. Progress goes to standard error.

| Control | Behavior |
| --- | --- |
| `--only` | Choose styles in order. Omit it to render all 13. Duplicate names are ignored. |
| `--match` | Keep the project font, palette and chapter colors. The default variant sets its own font and palette and clears individual color overrides in the copy. |
| `--compact` | Set one policy across the batch. |
| `--compare-compact` | Select multiple policies, each in its own folder. Use this in place of `--compact`. |
| `--at-chapters` | Export numbered PNGs at chapter start times. Omit `--at`. |
| `--manifest` | Write `manifest.json` with relative paths and effective settings. Rendered formats also include the engine's selected text, label kind and width budget in logical canvas units. |
| `--format` | Select `png` (default), `json`, `mov` or `mp4`. MP4 requires `-i SOURCE`. |

For each rendered file, follow its `labelPlan` key into `labelPlans` in the manifest. Inspect `index` and `tick` entries for chapters that might benefit from a shorter label. An empty array indicates a style or setting without per-segment labels. Each plan is shared across timestamps. A manifest can include chapter text, so review it before sharing.

Single exports use `--style` to select one of `folio`, `tide`, `signal`, `blocks`, `capsule`, `arrow`, `rail`, `cat`, `paper`, `news`, `ticks`, `line` or `ring`. A JSON project without a style uses `blocks`. The `--palette` choices are `coast`, `tea`, `ink`, `pop`, `dusk`, `navy` and `signal`. Per-chapter `color` values override the palette.

## Export a transparent movie

Install [FFmpeg](https://ffmpeg.org/download.html) and ffprobe on PATH. FFmpeg 6 or later is recommended. Check that the selected encoder is available with `ffmpeg -encoders`. Test a few seconds before a full-length render.

```sh
python cli/render.py out/trip.json --at 6 --length 3 --fps 30000/1001 -o out/test.mov
python cli/render.py out/trip.json --size 3840x2160 --fps 30000/1001 -o out/master.mov
python cli/render.py out/trip.json --codec qtrle --size 1080x1920 --position top -o out/vertical.mov
python cli/variants.py --dense --only folio tide --format mov --length 4 --fps 24 --codec qtrle --out out/motion
```

- MOV defaults to ProRes 4444 using `prores_ks`. Set the editor's alpha interpretation to Straight and place the overlay on a track above the original. QuickTime Animation via `--codec qtrle` preserves 8-bit ARGB. Confirm codec support in your target editor.
- The default frame is 1920×1080 at 30 fps. Frame zero samples `--at` seconds into the project. Later frames add their zero-based index divided by the frame rate. The output length rounds up to a whole number of frames. A clip starting at 6 seconds belongs at 6 seconds on the edit timeline.
- For longer renders, `--strip 320` sends only the first 320 pixels from the selected edge to the encoder and restores the full frame dimensions. A value that is too small clips shadows, titles or motion. Test the narrowest chapters first, or omit this option for full-frame rendering.

## Composite a finished MP4

```sh
python cli/render.py out/trip.json -i source.mp4 -o out/final.mp4
python cli/render.py chapters.txt -i source.mp4 --style capsule --palette dusk -o out/alternate.mp4
```

The first video stream excluding cover art determines the frame size and duration. Output uses H.264, 8-bit 4:2:0 and the first audio stream, if present, re-encoded as AAC at 192 kb/s. Additional audio streams, subtitle tracks and attachments are omitted. For HDR, wide-gamut material or multitrack audio workflows, export a transparent MOV and finish in an editor. Direct compositing requires square pixels and even dimensions.

The source's average frame rate sets overlay sampling unless overridden with `--fps`. For exact frame matching, conform variable-rate sources to a constant rate first. A duration mismatch greater than one average frame stops export. Use `--fit` to scale chapter starts after a uniform speed change. Use `--duration` to change the end time while keeping chapter starts fixed.

Existing outputs are protected. For single exports, `--force` allows replacement after a successful render. Inputs and outputs must have distinct paths.

## Optional Node.js backend

Node.js 20 or later with `@napi-rs/canvas` can replace Chromium and Playwright. Python still runs the CLI and FFmpeg still encodes movies. Font fallback and antialiasing can differ between engines. The Node bridge executes the bundled engine script from `index.html`, so use a trusted copy of Progress Bard and import third-party timelines as data files.

```sh
npm install --prefix cli --no-save @napi-rs/canvas@0.1.100
python cli/render.py --engine node --style paper --at 12 -o out/paper-node.png
python cli/variants.py --engine node --dense --only folio tide --out out/node
```

## Verify the installation

Run the test for your chosen engine. It uses a temporary folder, synthetic black frames and silent audio. Checks cover UTF-8 input, compact policies, all 13 project presets, per-chapter previews, alpha, frame counts, fractional rates, MP4 audio mapping and overwrite protection.

```sh
python cli/smoke.py
python cli/smoke.py --engine node
```
