# Changelog

The first public release was 0.9. Earlier versions were developed privately; this is a summary of
what each one added.

## 0.11.0 (27 December 2026) — five ways to tell time

- **Four new skins, each its own picture of time** rather than another edge on the same slips:
  `train` (*Last Train*, a route map: chapters are stations, a train carries the playhead), `tide`
  (*Undertow*, played time is water that has come in and a woodcut wave breaks at the playhead),
  `press` (*Extra!*, one line of newspaper type, inked in reverse as it plays) and `city` (*Night
  Shift*, a pixel street whose windows light up block by block). Each keeps every chapter at its true
  length and passes the progress contract with names and as a narrow strip, on both edges.
- **`--looks` shows six**: `paper`, `train`, `tide`, `press`, `city` and `classic`. The 0.9 trims of
  paper (`tape`, `sprocket`, `ink`, `pixel`, `tabs`) still work with `--skin`, so earlier commands
  reproduce, but are no longer shown.
- **The website is a chapter theatre**: paste your own chapter list and see it drawn over a film, in
  every look, colour and rider, by the same renderer as the gallery. Your list stays in the page.
  Built by `scripts/site_build.py` from `site/`; the 0.10 field test and its receipts are under `/proof/`.
- **The site, redesigned: five worlds, one second.** The five looks are drawn side by side, enlarged
  until chapter names read, all at the same second and on the same playhead; the film keeps its real
  size beside them. Drag any roll to move through the film, choose one to put it on the film and in
  your command, use the arrow keys between chapters. New type (Barlow Condensed, and IBM Plex Sans and
  Mono as renamed subsets, all OFL) and a colour per look.
- **Names stay whole where the playhead crosses them**: with names shown, Undertow's wave breaks
  under the text line and Extra!'s composing rule stops short of the type.
- `scene.js` `render()` takes an optional view window and composites only those columns, so a close-up
  of a long bar costs what it shows (`tests/scene_view.py`: 120 windows match a full render).
- The README pictures are drawn by `scripts/readme_pictures.py` from the bundled example films, in
  the site's look, with the current renderer.
- `tests/test_strip_skins.py` checks the new skins by behaviour (the narrow strip plays to the exact
  column; a cut between two chapters of the same colour still shows), and `tests/desk_parity.py`
  covers them.

## 0.10.1 (27 December 2026) — the desk and the master agree on polygons

- **Polygons** in version 2 scenes are filled by exact area coverage, as the browser desk fills them.
  Pillow also filled the pixels on a polygon's right and bottom edges, so polygon skins (`ink`, `tape`,
  `pixel`, …) came out about half an output pixel larger than in the desk and the gallery. Now each
  edge pixel blends by the share of it the shape covers, a shape on whole pixels covers exactly what a
  box covers, and thin or slightly slanted shapes keep their area in every pixel instead of vanishing
  or breaking into gaps. `tests/desk_parity.py` passes again: the `ink` skin went from 0.880 to 0.926
  (threshold 0.9), and no case scores lower than in 0.10.0 (#2). Version 1 scenes are unchanged.
  New: `tests/test_polygon_fill.py`. Polygon skins cost about 10–20% more CPU per frame.

## 0.10 — one command, cut paper, and faster

Nothing in 0.9 is removed: `scripts/title_strip.py` and the commission tools take the same arguments. What is
new is one command for the whole job.

- **`make.py`**: a film and the chapter list a creator already writes for YouTube (`0:00 Intro` …) in;
  `with-bar.mp4` (the film with its bar, original sound kept), `overlay.mov` (the bar alone, with
  alpha), `preview.png` (a colourful, detailed chapter in the body of the film, at a moment when the playhead clears its name) and a receipt out. It finds a font that can write the titles' script (Latin, Chinese,
  Japanese, Korean), accepts a project `.json` too, and never writes into a folder that holds results
  (without `-o` it picks `out/FILM`, then `out/FILM-2`, …).
- **Defaults**: `make.py` draws `--skin paper` in the light `--palette vellum` unless told
  otherwise; `classic` and `original` stay available by name.
- **`uv run make.py`**: `make.py` declares its packages (PEP 723), so with uv there is no virtual
  environment or `pip install` step. `--no-film` writes only `overlay.mov` and skips the film's re-encode.
- **Skins that look different at film size**: `tape` has torn ends and stitches along both edges, `ink`
  a wavering wash with a ruled ink line, and `pixel` whole-pixel steps and a bevel on every cell (light above, dark below).
- **`kiln` keeps the whole film visible**: its unplayed chapters are tinted more strongly, so on a dark film
  the chapters still to come no longer sink into the picture.
- **`overlay.mov` in an editor's engine**: `tests/overlay_in_mlt.py` lays it over the film with MLT's `melt`
  (Shotcut, Kdenlive), from the start and after a seek, and checks the bar lands where `make.py` burns it.
- **`--overlay-all-key`**: `overlay.mov` with every frame a key frame, for editors that refuse delta frames;
  `make.py` checks it decodes to the same pixels before delivering it.
- **Chapter names that fit**: `0:29 Scoring the crust | Scoring` gives a chapter a word of your own for
  the bar; without one, a title too long for its segment falls back to its first real word instead of
  a blank segment. Before the long render, `make.py` counts full titles, your short names and shortened ones, and gives the line to write for each shortened chapter.
- **`preview-closeup.png`**: the bar around the playhead in the preview frame, drawn again by the same renderer at up to four times the size, crisp enough to read and share. It starts and ends on chapter cuts and holds the bar, its rider and a sliver of the picture.
- **`make.py --looks`**: every skin on a frame of your own film, in the palette and rider you chose,
  in seconds, before you commit to a full render; `looks-closeup.png` shows each skin's bar close up; each
  skin is labelled with what sets it apart (in the narrow `--names none` strip, which has no room for
  those words, by its name alone).
- **`--looks` shows palettes and riders too**: `palettes-closeup.png` (all eight palettes) and
  `riders-closeup.png` (all eight riders, drawn larger around the playhead), each in your skin, labelled
  with what it suits.
- **A hint for dark films**: with the default light palette, `make.py` measures the strip of picture the
  bar will cover and, when it is dark, suggests `--palette kiln` before anything is drawn.
- **`vellum`'s playhead is terracotta**, so on the light palette it no longer reads as one more ink cut.
- **A `paper` skin**: each chapter a scissor-cut slip laid over the last with a soft shadow; the current
  slip lifts off the page on its cut, and with names the slips are nearly opaque, like paper. Square-cornered like every skin; it keeps the progress contract
  on all three example films in every palette.
- **Faster delivery, same bytes**: frames are drawn on several cores and the transparent master and
  the composited proof are encoded from one pass; sampling and the decoded-frame checks run their
  FFmpeg seeks side by side. On one laptop the whole `make.py` run on the 46 s example became about
  three times faster (times vary with the machine and the resolution); masters and proofs are byte-identical to the single-process render.
- **desk_parity** now judges shapes by alpha coverage. The narrow strip's old 0.866 came from a
  half-covered edge row thresholded into a full disagreement, not from a drawing difference (#1).
- `commission/contract.py` no longer fails on a Windows console that cannot print `≥`.
- Receipts print paths relative to where the replay runs, or under `~`, never a user or temporary folder name.
- The gallery fits a 390 px phone (its picks grid asked for 520 px), and the gallery, the desk and the
  edge preview have square corners like the bars they show, the time slider's handle included.

## 0.9 — skins, palettes, riders and a gallery

- Title Strip gains three families that compose at generation time, one of each per scene:
  **skins** (`classic`, `tape`, `sprocket`, `ink`, `pixel`, `tabs`; all square-cornered),
  **palettes** (`original`, `pastel`, `risograph`, `neon`, `vellum`, `kiln`, `transit`, `film`) and
  **riders** (`crab`, `loaf`, `tram`, `lantern`, `boat`, `sprout`, `bot`, `runner`, `none`, or one
  drawn in a text file, see `examples/riders/cat.txt`).
- Every 0.8.1 call draws exactly what it drew before (only the plate scene's prose note changed).
- `scripts/strip_gallery.py` writes one offline page: a player with an enlarged view of the bar
  around the playhead, pickers for film, skin, colours, rider and names, stacked comparisons of
  just the bar at one moment, and progress-contract results for the measured combinations.
- Riders are compiled from character rows (`scripts/sprites.py`) into scene layers.

## 0.8.1 — a lighter, narrower Title Strip

- Strip height with names 16 thousandths of the frame width (31 px at 1080p), down from 24.
- A lighter ground under every segment and a lighter unplayed hue, so more of the film shows.

## 0.8 — colour blocks by default, bar labels, a narrow strip

- The 0.6 colour blocks are the default again; the 0.7 plate stays as `--style plate`.
- An optional per-chapter `bar` label: a short plain phrase written in the bar before the title.
  `scripts/bar_labels.py` reports what each segment can say.
- `--names none`: a narrow strip without text that keeps colour, cuts and the rider.
- The small pixel crab rider walks with the playhead on the strip.

## 0.7 — the plate

- A calmer Title Strip: a dark name plate over a thin time track where colour, cuts and the needle
  live; whole names in three inks; a current-name layout for dense films.
- Colours can be measured from the film (`--film`).

## 0.6 — Title Strip

- Chapter names inside the bar, segments at their true length, each in its chapter's hue, dimmed
  until played.
- The current name changes colour exactly where the fill passes under it.
- Scene language: a `fit` text field (title, short name, emoji or number, whichever fits) and
  `clipLeft` / `clipRight` on any layer.

## 0.5 — Phase Ribbon

- A quiet ribbon on the top edge with one hue per chapter, a needle at t/d and a small rider.
- Progress contract P4 made fair to marks that move with the playhead.
- `scripts/edge_advisor.py` suggests the quieter edge of the frame.
- `scripts/chapters_export.py` writes YouTube description timestamps and FFMETADATA chapters.

## 0.4 — Edge Rail and the progress contract

- Edge Rail: a full-width rail with a lens on the current chapter.
- The progress contract (`commission/contract.py`): five checks measured on rendered frames — a
  whole-film track, the played part at t/d, boundaries at their true places, the new chapter shown
  within two frames of the cut, and a bar at least 2 px thick on a 390 px wide phone.

## 0.3 — scene language v2, the review desk and delivery

- Scene language version 2: author controls, reserved regions, opacity, reduced motion, revision
  lineage and colour emoji.
- `bard.py desk`: an offline review page over the real film with the author's controls.
- `bard.py deliver`: a transparent master, review sheets and a proof, checked frame by frame
  against independent renders.

## Earlier

- The Studio (`index.html`), a browser editor for chapter overlays, and its batch CLI.
- The commission workbench: a data-only scene language with Python and browser renderers.
