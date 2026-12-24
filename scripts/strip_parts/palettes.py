"""Named palette families for Title Strip.

A palette is more than chapter colours: it fixes the ground under the strip, the needle, and the two
label inks (dark `ink` on played colour, light `paper` on unplayed ground, with a soft `halo` copy
behind it), because those must be chosen together to stay legible over film.

    original   the 0.6-0.8 colours, dark smoked ground
    pastel     soft morning glaze: apricot, periwinkle, seafoam ...
    risograph  punchy soy-ink print colours
    neon       arcade and night market; a firmer midnight ground for hot highlights
    vellum     a light frosted-paper ground with sumi ink: for bright, white footage
    kiln       earth, bread and studio-craft glazes
    transit    ten metro-line colours, far apart: for films with many chapters
    film       each chapter's colour taken from its own frames (film_palette.py; needs a job)

Colours were chosen in a design study (22 December 2026) and are checked by
tests/test_strip_parts.py: played-label contrast over black and white footage, and no two
neighbouring chapters alike.
"""

BASE = {"ground": "#0B0C10", "ground_opacity": 0.3, "dim": 0.18, "played": 0.66, "needle": "#FFFFFF",
        "ink": "#111216", "paper": "#F4F1EA", "halo": "#000000", "halo_opacity": 0.55, "light": False}

FAMILIES = {
    "original": {
        "note": "The 0.6-0.8 colours on a dark smoked ground.",
        "colours": ["#E0A458", "#8FA8FF", "#4FD1B5", "#C59BFF", "#66D4F2", "#FFD84D", "#FF7A7A", "#9BE07A",
                    "#F08A62"],
    },
    "pastel": {
        "note": "Soft morning glaze: airy, low-glare colours for daylight footage.",
        "colours": ["#F4B886", "#9AC0FF", "#7DE0C8", "#D4B2FF", "#88DCF5", "#FFE27A", "#FFA6B4", "#B2E68C",
                    "#F7B099"],
        "ground": "#141821", "ground_opacity": 0.34, "dim": 0.16, "played": 0.7, "ink": "#161820",
        "paper": "#F7F5F0", "halo": "#0E1118", "halo_opacity": 0.6,
    },
    "risograph": {
        "note": "Indie soy-ink print: punchy colours that stay clean at low opacity.",
        "colours": ["#FF6B9D", "#3AD2B6", "#FFD23F", "#6C9EFF", "#FF8552", "#5CE1E6", "#C58BFF", "#9EE35B",
                    "#FFB36B"],
        "ground": "#1B1726", "ground_opacity": 0.38, "dim": 0.2, "played": 0.74, "needle": "#FFFDF5",
        "ink": "#181320", "paper": "#FFF9EC", "halo": "#120E1A", "halo_opacity": 0.62,
    },
    "neon": {
        "note": "Arcade and night market: luminous colours on a firmer midnight ground.",
        "colours": ["#4FFFB0", "#FF6AD5", "#5CE6FF", "#FFE652", "#B88CFF", "#FF8A5B", "#A6FF4D", "#73A8FF",
                    "#FF7597"],
        "ground": "#080A14", "ground_opacity": 0.46, "dim": 0.22, "played": 0.76, "ink": "#0A0D18",
        "paper": "#F2F7FF", "halo": "#05070F", "halo_opacity": 0.7,
    },
    "vellum": {
        "note": "Frosted warm paper with sumi ink and highlighter washes: for bright, white footage.",
        "colours": ["#E8C374", "#A7C7E7", "#A8D8B9", "#E7A9A9", "#CBB8E6", "#9CD6D6", "#EFE08B", "#D4D994",
                    "#F0B98C"],
        "ground": "#F5EFE4", "ground_opacity": 0.56, "dim": 0.14, "played": 0.78, "needle": "#B8452B",   # terracotta: the playhead must not read as one more ink cut
        "ink": "#1B1713", "paper": "#2B251F", "halo": "#FFFDF8", "halo_opacity": 0.45, "light": True,
        "boost": 0.24,   # a light wash needs a stronger lift to mark the current chapter
    },
    "kiln": {
        "note": "Earth, bread and studio-craft glazes that sit well with food, wood and skin.",
        "colours": ["#E5AF67", "#95B89E", "#90A8C3", "#E29B84", "#D8C87A", "#B8A3C7", "#8EC0B8", "#DFAA8B",
                    "#B3C48A"],
        "ground": "#1C1713", "ground_opacity": 0.36, "dim": 0.18, "played": 0.72, "needle": "#FFF6E6",
        "ink": "#1A1410", "paper": "#F7EFE2", "halo": "#120E0B", "halo_opacity": 0.6,
    },
    "transit": {
        "note": "Ten metro-line colours, far apart, for films with many chapters.",
        "colours": ["#FF9F40", "#5BA4FF", "#47D18C", "#FF7085", "#B388FF", "#38D4E6", "#FFD447", "#95D65C",
                    "#FF8A65", "#8EA8C3"],
        "ground": "#10141C", "ground_opacity": 0.38, "dim": 0.2, "played": 0.74, "ink": "#0F131A",
        "paper": "#F4F7FA", "halo": "#090C12", "halo_opacity": 0.62,
    },
}
NAMES = list(FAMILIES) + ["film"]


def resolve(name="original", job=None, custom=None):
    """A full palette spec: chapter colours plus ground, needle and label inks.

    name: a family, or "film" (needs job). custom: a list of #RRGGBB that replaces the colours
    (keeping the family's ground and inks).
    """
    if name == "film":
        if job is None:
            raise ValueError("palette film needs a job")
        import film_palette
        colours, _ = film_palette.palette(job)
        spec = dict(BASE, name="film", note="Each chapter's colour taken from its own frames.", colours=colours)
        spec["ground"], _ = film_palette.tones(job)
        return spec
    if name not in FAMILIES:
        raise ValueError(f"unknown palette {name!r}; choose from {', '.join(NAMES)}")
    spec = dict(BASE, name=name, **FAMILIES[name])
    if custom:
        spec["colours"] = list(custom)
    return spec
