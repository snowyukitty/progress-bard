#!/usr/bin/env python3
"""Make the website's web fonts: Latin subsets in WOFF2 of OFL fonts, with their licences.

    python scripts/site_fonts.py SOURCE_DIR

SOURCE_DIR holds the original files from github.com/google/fonts (ofl/barlowcondensed,
ofl/ibmplexsans, ofl/ibmplexmono), one folder each with its OFL.txt. Writes site/fonts/. The bar
labels themselves use Atkinson Hyperlegible Next, copied by site_build.py --fonts.

IBM Plex is licensed with the Reserved Font Name "Plex", and a subset is a Modified Version under the
OFL, so the Plex subsets are renamed Bard Sans and Bard Mono (in their files and their name tables).
Barlow has no reserved name and keeps its own.
"""
import io
import shutil
import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parents[1]
LATIN = ("U+0020-007E,U+00A0-00FF,U+0131,U+0152-0153,U+02C6,U+02DA,U+02DC,U+2013-2014,U+2018-201E,"
         "U+2022,U+2026,U+2032-2033,U+2039-203A,U+20AC,U+2122,U+2190-2193,U+2212,U+00D7")
FONTS = [  # (source folder, file, output name, variable-axis pins)
    ("barlowcondensed", "BarlowCondensed-ExtraBold.ttf", "barlow-condensed-800.woff2", None),
    ("barlowcondensed", "BarlowCondensed-SemiBold.ttf", "barlow-condensed-600.woff2", None),
    ("ibmplexsans", "IBMPlexSans[wdth,wght].ttf", "bard-sans.woff2", {"wdth": 100, "wght": (400, 700)}),
    ("ibmplexmono", "IBMPlexMono-Regular.ttf", "bard-mono-400.woff2", None),
    ("ibmplexmono", "IBMPlexMono-Medium.ttf", "bard-mono-500.woff2", None),
]


# OFL Reserved Font Names: a modified version may not use them
RENAME = [("IBM Plex Sans", "Bard Sans"), ("IBM Plex Mono", "Bard Mono"), ("IBMPlexSans", "BardSans"),
          ("IBMPlexMono", "BardMono"), ("IBM Plex", "Bard"), ("Plex", "Bard")]


NAME_IDS = {1, 3, 4, 6, 16, 17, 18, 20, 21, 22, 25}   # the font's names; copyright (0), trademark (7)
                                                  # and the licence (13, 14) stay as they are


def rename(font: TTFont) -> None:
    for rec in font["name"].names:
        if rec.nameID in NAME_IDS or rec.nameID >= 256:
            text = rec.toUnicode()
            for old, new in RENAME:
                text = text.replace(old, new)
            rec.string = text
    assert not any("Plex" in r.toUnicode() for r in font["name"].names if r.nameID in NAME_IDS)


def main(src: Path) -> None:
    out = ROOT / "site" / "fonts"
    out.mkdir(parents=True, exist_ok=True)
    for folder, name, target, pins in FONTS:
        font = TTFont(src / folder / name, lazy=False)
        if pins:
            buf = io.BytesIO()
            instancer.instantiateVariableFont(font, pins).save(buf)
            buf.seek(0)
            font = TTFont(buf, lazy=False)
        opts = subset.Options()
        opts.flavor = "woff2"
        opts.layout_features = ["kern", "liga", "calt", "tnum", "lnum", "case", "ss01", "ss02"]
        opts.name_IDs = ["*"]
        sub = subset.Subsetter(opts)
        sub.populate(unicodes=subset.parse_unicodes(LATIN))
        sub.subset(font)
        if folder.startswith("ibmplex"):
            rename(font)
        font.flavor = "woff2"
        font.save(out / target)
        print(f"{target}: {(out / target).stat().st_size // 1024} KB")
    for folder in {f[0] for f in FONTS}:
        shutil.copyfile(src / folder / "OFL.txt", out / f"OFL-{folder}.txt")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
