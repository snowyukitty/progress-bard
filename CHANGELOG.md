# Changelog

The first public release is 0.9. Earlier versions were developed privately; this is a summary of
what each one added.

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
