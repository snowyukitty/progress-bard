# Progress Bard

**Chapter progress bars burned into a film.** A thin bar on the edge of the picture shows the whole
film, every chapter at its true length and where you are now, so a viewer who glances at any frame
knows how far through they are and which part is playing.

The bar is part of the picture, so it stays when a player hides its controls and travels with the
file wherever it is posted. Everything runs locally: no account, server or model.

```sh
python make.py my-film.mp4 chapters.txt --looks            # every skin on a frame of your film, in seconds
python make.py my-film.mp4 chapters.txt --skin paper       # the film with its bar, in out/my-film
```

`chapters.txt` is the timestamp list you already write for YouTube (`0:00 Intro`, `1:05 The kitchen`,
…). Out come `with-bar.mp4`, the film with its bar and its own sound (the picture is re-encoded with
H.264 at high quality; keep your original), `overlay.mov`, the bar alone as QuickTime Animation with an
alpha channel, to lay over your edit in an editor that reads it, `preview.png`, one frame to check the
look (`preview-closeup.png` draws its bar again at a larger size), and a receipt of what was checked. A title too long for its segment shows a shorter word; choose
the word yourself with `1:05 The kitchen at dawn | Kitchen`. Before rendering, `make.py` lists every
chapter that will not show its full title.

![Title Strip skins](docs/media/title-strip-0.10-skins.png)

## Title Strip

The main design. One segment per chapter, each in its own colour; the chapter names sit inside the
bar; the played part fills in at exactly t/d; a small pixel rider walks under the playhead and gestures
once at each cut. On a film whose names do not fit, it becomes a narrow strip without text.

Choose three things when you make one:

- **Skin**: `classic`, `paper` (scissor-cut slips laid one over the next), `tape` (washi tape with stitches), `sprocket` (film stock with a perforation
  rail), `ink` (watercolour and a hand-ruled edge), `pixel` (an 8-bit strip), `tabs` (index tabs; the
  current one steps out).
- **Colours**: `original`, `pastel`, `risograph`, `neon`, `vellum` (light paper for bright footage),
  `kiln`, `transit` (ten colours for dense films), or `film` (measured from the frames).
- **Rider**: `crab`, `loaf`, `tram`, `lantern`, `boat`, `sprout`, `bot`, `runner`, `none`, or one you
  draw in a text file ([examples/riders/cat.txt](examples/riders/cat.txt)).

![The rider family](docs/media/title-strip-0.9-riders.png)

Every design is checked against the **progress contract**, measured on rendered frames rather than
trusted: a whole-film track, the played part at t/d, chapter boundaries at their true places, the new
chapter shown within two frames of the cut, and a bar at least 2 px thick on a 390 px wide phone. The
gallery's default set (268 combinations: the picks, every skin with every palette, every rider on the
classic strip) passes; check your own take with `commission/contract.py` (below).

### Try it

Python 3.10+, the packages Pillow 10.1+, numpy and regex, and FFmpeg with ffprobe on PATH.

```sh
git clone https://github.com/snowyukitty/progress-bard && cd progress-bard
python -m pip install "Pillow>=10.1" numpy regex

# One command, on the bundled 46-second example film (under a minute on a laptop)
python make.py examples/films/overnight-proof.mp4 examples/films/overnight-proof.txt -o out/first --skin paper
# open out/first/with-bar.mp4; run it again and the results go to a new folder unless you name one
```

`make.py` finds a font that can write your chapter titles (Latin, Chinese, Japanese or Korean) and
uses several cores for long films. The rest of this section is the toolkit underneath it, for when you
want to choose and tune by eye. There, pass any font file with the glyphs you need wherever it says
`FONT`, for example
`C:/Windows/Fonts/segoeui.ttf` (Windows), `/System/Library/Fonts/Supplemental/Arial.ttf` (macOS) or
`/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf` (Debian and Ubuntu, package `fonts-dejavu-core`).

```sh
# The gallery: one player, every skin, colour and rider on three synthetic films
python scripts/strip_gallery.py --font FONT -o out/gallery   # add --contract to measure the default set
# open out/gallery/index.html

# Make a strip for a film and watch it over the footage
python scripts/title_strip.py --film trials/overnight-proof/job --skin tape --palette kiln --rider loaf -o out/take.json
python commission/bard.py desk trials/overnight-proof/job out/take.json -o out/desk.html \
    --video examples/films/overnight-proof.mp4 --font FONT

# Check the contract, then render a transparent master
python commission/contract.py trials/overnight-proof/job out/take.json
python commission/bard.py deliver trials/overnight-proof/job out/take.json -o out/delivery \
    --video examples/films/overnight-proof.mp4 --font FONT --size 1280x720
```

For your own film: `python commission/bard.py prepare FILM.mp4 PROJECT.json -o JOB` samples it into a
job folder (a project is the chapter list with start times; see `examples/films/*.json`). Then
`scripts/bar_labels.py JOB` shows what each segment can say, and helps you write short labels for
the bar.

### Draw a rider

Rows of characters, one or two poses separated by a blank line: `C` the chapter's colour, `I` ink,
`H` highlight, `F` a flash on the cut, `.` empty. At most 16 × 10.

```text
name: cat
gesture: spring

.C.....C...
.CC...CC...
.CCCCCCC...
.CICCCIC...
.CCCHCCC..C
..CCCCCC.C.
..CCCCCCCC.
..I.I..I.I.
```

`python scripts/title_strip.py --rider my-rider.txt -o take.json`

## Other parts

| Part | What it is |
| --- | --- |
| [Studio](index.html) | A self-contained browser editor for chapter overlays with 13 built-in treatments, label policies for Latin, Hanzi, kanji and emoji, and PNG or transparent MOV export. Open `index.html` in desktop Chrome or Edge. |
| [Commission workbench](commission/README.md) | A small data-only scene language (boxes, ellipses, polygons, curves, text, with arithmetic over time and chapters), a Python renderer, a matching browser renderer, the progress contract, an offline review desk and a delivery step that checks decoded frames against independent renders. Bars are written as scenes; a person or a coding agent can write a new one for a particular film. [FILM-COMMISSION.md](FILM-COMMISSION.md) is the brief for that. |
| [Other scene generators](scripts/) | `edge_rail.py` (a rail with a lens on the current chapter) and `phase_ribbon.py` (a quiet ribbon that stays out of the subtitles). |
| [CLI](cli/README.md) | Batch PNG, MOV and MP4 renders of Studio projects through Chromium. |

The three example films in `examples/films/` and their jobs in `trials/` are synthetic, drawn by
`scripts/fixture_films.py`.

## Tests

```sh
python -B commission/test_bard.py
python -B commission/test_contract.py
python -B tests/test_title_strip.py
python -B tests/test_strip_parts.py
python -B tests/test_strip_skins.py
python -B tests/test_film_palette.py
python -B tests/test_make.py
python tests/formula_parity.py
python tests/desk_parity.py --font FONT     # needs Playwright and Chromium (setup in cli/README.md)
```

All of these pass on Windows 11 with Python 3.12. `desk_parity.py` compares the browser renderer
(desk and gallery) with the Python one by alpha coverage; text-only cases are held to a looser bound,
since the two draw strokes of slightly different weight. [CHANGELOG.md](CHANGELOG.md) summarises each
version.

## Contributing

Issues and pull requests are welcome. In a report, give your OS, Python and FFmpeg versions and the
exact command; reproduce with the synthetic films in `examples/films/` or a film you may share, never
private footage. In a pull request, say which of the tests above you ran.

## Status

Version 0.10. Tested on Windows 11 with Python 3.12 and FFmpeg 5; other platforms are expected to
work but are less tested. A first-time-viewer study of chapter labels has not been run, and colour
fidelity in specific editing applications is unverified.

## Licence

[MIT](LICENSE).
