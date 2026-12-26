# Progress Bard

**Chapter progress bars burned into a film.** A thin bar on the edge of the picture shows the whole
film, every chapter at its true length and where you are now, so a viewer who glances at any frame
knows how far through they are and, where the names fit, which part is playing.

**Why not the player's own chapters?** Player chapters belong to one player, and how and when they
show depends on that player and its controls. This bar is part of the picture: it stays when the controls hide, and it travels
with the file into embeds, reposts, downloads and projectors. Everything runs locally: no account,
server or model.

![Two example films with their chapter bars burned in, one bar drawn at full size, and the chapter list it came from](docs/media/readme-hero.png)

Try it on your own chapter list, in the browser, at [progress-bard.pages.dev](https://progress-bard.pages.dev/): paste it, pick a look, watch it drawn over a film. First time here? [Set it up and run the bundled example](#try-it). Then, on your own film:

```sh
# every skin, palette and rider on a frame of your film, in seconds: looks.png, looks-closeup.png,
# palettes-closeup.png and riders-closeup.png in out/my-film-looks
python make.py --looks my-film.mp4 chapters.txt
# the film with its bar, in out/my-film (for a dark film, add --palette kiln)
python make.py my-film.mp4 chapters.txt
```

Without options you get `paper` slips in the light `vellum` colours, nearly opaque under the names;
when the edge of your picture is dark, `make.py` says so and suggests `--palette kiln`. To change the look, pass a
name from the comparison to `--skin`, and a colour set to `--palette`.

`chapters.txt` is the timestamp list you already write for YouTube (`0:00 Intro`, `1:05 The kitchen`,
…; `[12:30] Baking` and `Title (3:10)` work too). A title too long for its segment shows its first real word; choose the words yourself with
`1:05 The kitchen at dawn | Kitchen`. Before rendering, `make.py` counts what each chapter will show,
for example `names: 8 of 10 chapters show their full title, 1 the short name you gave, 1 a shorter word`,
and names each shortened chapter with the line to write instead.

```text
0:00 Intro
1:05 The kitchen at dawn | Kitchen
4:30 Kneading
```

| Out | What it is |
|---|---|
| `with-bar.mp4` | your film with its bar and its own sound; the picture is re-encoded with H.264 at high quality, so keep your original |
| `overlay.mov` | the bar alone, QuickTime Animation with an alpha channel, to lay over your edit in an editor that reads it |
| `preview.png`, `preview-closeup.png` | one frame to check the look, and the bar in that frame drawn again at a larger size |
| `receipt.md` | what was checked: decoded frames on both sides of every chapter start against independent renders |
| `looks.png`, `looks-closeup.png` | with `--looks` only: every skin on the same frame, full width and close up (in `out/FILM-looks`) |
| `palettes-closeup.png`, `riders-closeup.png` | with `--looks` only: every palette and every rider on that frame, in your skin, close up |

| Option | Default | Choices |
|---|---|---|
| `--looks` | off | instead of the film: every skin, palette and rider on one frame of it, in seconds |
| `--skin` | `paper` | `paper`, `train`, `tide`, `press`, `city`, `classic`; also `tape`, `sprocket`, `ink`, `pixel`, `tabs` |
| `--palette` | `vellum` | `original`, `pastel`, `risograph`, `neon`, `vellum`, `kiln` (clay, sage and brown, for dark films), `transit`, `film` (taken from your frames), or `#RRGGBB,…` |
| `--rider` | `crab` | `crab`, `loaf`, `tram`, `lantern`, `boat`, `sprout`, `bot`, `runner`, `none`, or a rider file |
| `--place` | `top` | `top` (clear of subtitles) or `bottom` |
| `--no-film` | off | write only `overlay.mov` (and the receipt), skipping `with-bar.mp4` and its re-encode |
| `--overlay-all-key` | off | write `overlay.mov` with every frame a key frame, for editors that refuse delta frames (Premiere lists "Animation (without delta frames)"); same pixels, about ten times larger |
| `--names` | `auto` | `inside` (names in the bar), `none` (a narrow strip without text), `auto` decides from the room each chapter has |
| `-o` | `out/FILM` | any new folder; `make.py` never writes into a folder that holds results |

Rendering is not instant: the time grows with the film's length and resolution. On the test laptop the
46-second example at 1920x1080 has taken between about two and five times its own length (the machine's load
matters), so plan on up to an hour or more for a 15-minute 1080p film. Run `--looks` first: it shows every look without rendering the film.

**On a phone held upright** the bar, its colours and the playhead stay visible, but the chapter names
become too small to read; they are for larger screens and full-screen viewing. If your audience
watches mostly on phones, compare `--names none` (a narrow strip without text) in `--looks`.

## Title Strip

The main design. One segment per chapter, each in its own colour; the chapter names sit inside the
bar; the played part fills in at exactly t/d; a small pixel rider walks under the playhead and gestures
once at each cut. On a film whose names do not fit, it becomes a narrow strip without text.

Choose three things when you make one:

- **Skin**: five pictures of time, and a quiet one.
  - `paper`: scissor-cut slips, one per chapter, laid one over the next (the default).
  - `train`, *Last Train*: a route map. Chapters are stations on one line; the played track takes each
    line's colour, and a small train carries the playhead, its door opening at each station.
  - `tide`, *Undertow*: played time is water that has come in, and at the playhead one woodcut wave
    breaks forward over the calm water ahead.
  - `press`, *Extra!*: the chapters set as one line of newspaper type, numbered in red, inked in
    reverse as they play, with a red composing rule for the playhead. For talks, interviews and documentaries.
  - `city`, *Night Shift*: a pixel street at night. Each chapter is a block of houses whose windows
    light up as the film reaches them, up to a searchlight at the playhead.
  - `classic`: flat blocks, names inside, as in 0.8.

  `tape`, `sprocket`, `ink`, `pixel` and `tabs` are the 0.9 trims of `paper` (the same slips with other
  edges). They still work, so earlier commands reproduce, but `--looks` no longer shows them.
- **Colours**: `original`, `pastel`, `risograph`, `neon`, `vellum` (light paper for bright footage),
  `kiln`, `transit` (ten colours for dense films), or `film` (measured from the frames).
- **Rider**: `crab`, `loaf`, `tram`, `lantern`, `boat`, `sprout`, `bot`, `runner`, `none`, or one you
  draw in a text file ([examples/riders/cat.txt](examples/riders/cat.txt)).

![The six looks at the same second of the bright example, each named with what sets it apart](docs/media/readme-skins.png)

![The eight palettes on the same frame](docs/media/readme-palettes.png)

![The eight riders under the playhead](docs/media/readme-riders.png)

They are drawn from the scenes `--looks` writes, here on the bright example film, by `scripts/readme_pictures.py`.

Every design is checked against the **progress contract**, measured on rendered frames rather than
trusted: a whole-film track, the played part at t/d, chapter boundaries at their true places, the new
chapter shown within two frames of the cut, and a bar at least 2 px thick on a 390 px wide phone. The
gallery's default set (405 combinations: the picks, every skin with every palette, every rider on the
classic strip) passes; check your own take with `commission/contract.py` (below).

### Try it

You need Python 3.10+ and FFmpeg with ffprobe on PATH; Git is handy but optional. The packages (Pillow 10.1+,
numpy and regex) are installed below. Check with `python --version` (`python3 --version` on macOS and Linux),
`ffmpeg -version` and `ffprobe -version`. To install what is missing, one command per line, then open a new
terminal:

```sh
# Windows
winget install Python.Python.3.12
winget install Gyan.FFmpeg
winget install Git.Git
# macOS, with Homebrew (brew.sh)
brew install python ffmpeg git
# Debian and Ubuntu
sudo apt install ffmpeg python3-venv git
```

Without Git, use Code > Download ZIP on the GitHub page, unpack it, open a terminal in that folder and skip the
`git clone` and `cd` lines below.

```sh
git clone https://github.com/snowyukitty/progress-bard
cd progress-bard
```

If you use [uv](https://docs.astral.sh/uv/), skip the virtual environment and the `pip install` line below:
`make.py` declares its packages, so `uv run make.py …` takes the place of `python make.py …`.

On macOS and Linux only, work in a virtual environment first (many system Pythons refuse a global
`pip install`; on Debian and Ubuntu, `venv` comes with the `python3-venv` package):

```sh
python3 -m venv .venv && source .venv/bin/activate
```

Then, on any system:

```sh
python -m pip install "Pillow>=10.1" numpy regex

# On the bundled 46-second example film: first every look, then the film with its bar
python make.py --looks --palette kiln examples/films/overnight-proof.mp4 examples/films/overnight-proof.txt
python make.py --palette kiln examples/films/overnight-proof.mp4 examples/films/overnight-proof.txt
```

The first command writes `looks.png`, `looks-closeup.png`, `palettes-closeup.png` and `riders-closeup.png`
to `out/overnight-proof-looks/`, the second
`out/overnight-proof/with-bar.mp4` and the rest. Run one again and its results go to a new folder (`out/overnight-proof-2`, …) unless you
name one with `-o`. For your own film, put your film and its timestamp list in place of the example's.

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
| [Website](site/) | The chapter theatre at progress-bard.pages.dev: a static page where a visitor's own chapter list is drawn over an example film by the browser renderer, and enlarged in all five looks at the same second (drag to scrub, choose one to put it on the film). `python scripts/site_build.py -o out/site --fonts FONTS` builds it (`FONTS` holds the Atkinson Hyperlegible Next files the bar is drawn in); the page's own OFL faces, Barlow Condensed and Bard Sans and Mono (IBM Plex Sans and Mono, renamed because "Plex" is a Reserved Font Name), are Latin subsets in `site/fonts/`, made by `scripts/site_fonts.py`. `scripts/site_card.py` renders the social card, `scripts/readme_pictures.py` the pictures in this README. |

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
python -B tests/test_polygon_fill.py
python tests/formula_parity.py
python tests/overlay_in_mlt.py --melt MELT FILM OUT   # overlay.mov in Shotcut's engine, see Status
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

Version 0.11. Tested on Windows 11 with Python 3.12 and FFmpeg 5.0 and 9.1; other platforms are expected to
work but are less tested. A first-time-viewer study of chapter labels has not been run. `overlay.mov` has been
laid over its film by MLT 7.43, the engine of Shotcut 26.11 and Kdenlive (`tests/overlay_in_mlt.py`, with the
`melt` that Shotcut ships): from the start and after a seek into the middle, the bar lands where `make.py`
burns it, within encoder noise; so does the `--overlay-all-key` version. Shotcut's own window, other editors,
and colour management there have not been tried. The example films are drawn, not filmed: run `--looks` on your own footage to judge a skin on
camera images.

## Licence

[MIT](LICENSE).
