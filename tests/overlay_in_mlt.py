"""overlay.mov in an editor's engine: composite it with MLT (the engine of Shotcut and Kdenlive) and compare.

    python tests/overlay_in_mlt.py --melt PATH/TO/melt FILM.mp4 OUT_DIR

FILM.mp4 is the film make.py was given and OUT_DIR the folder it wrote (with-bar.mp4, overlay.mov). melt lays
overlay.mov over the film twice, from the start and from a seek into the middle (overlay.mov keeps delta frames,
so a seek must decode from the key frame before it), and the bar rows of sampled frames are compared with
make.py's own with-bar.mp4. Both are lossy, so "the same" means within encoder noise; the film without the bar is
printed beside it for scale. Needs ffmpeg on PATH. Nothing is written outside a temporary folder.
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

NOISE = 4.0      # mean absolute difference on 0-255; encoder noise measured at about 1.4
BAR_ROWS = 48


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
                          "-show_entries", "stream=width,height,nb_read_frames", "-of", "json", str(path)],
                         capture_output=True, check=True, text=True).stdout
    s = json.loads(out)["streams"][0]
    return int(s["width"]), int(s["height"]), int(s["nb_read_frames"])


def rows(path, n, width):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf",
                          f"select=eq(n\\,{n}),crop={width}:{BAR_ROWS}:0:0", "-frames:v", "1",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(BAR_ROWS, width, 3).astype(int)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--melt", required=True, help="the melt executable (Shotcut ships it beside shotcut.exe)")
    ap.add_argument("film", type=Path)
    ap.add_argument("out", type=Path, help="the folder make.py wrote")
    a = ap.parse_args()
    ref, overlay = a.out / "with-bar.mp4", a.out / "overlay.mov"
    width, _, total = probe(ref)
    start = total // 2
    ok = True
    with tempfile.TemporaryDirectory() as tmp:
        full, seek = Path(tmp) / "full.mp4", Path(tmp) / "seek.mp4"
        for dest, cut in ((full, []), (seek, [f"in={start}", f"out={start + 119}"])):
            subprocess.run([a.melt, str(a.film), *cut, "-track", str(overlay), *cut,
                            "-transition", "qtblend", "a_track=0", "b_track=1",
                            "-consumer", f"avformat:{dest}", "vcodec=libx264", "crf=12", "an=1", "-quiet"],
                           check=True, capture_output=True)
        print(f"melt composite vs with-bar.mp4, bar rows, mean difference (film without the bar in brackets)")
        for n in np.linspace(5, total - 5, 6).astype(int):
            r = rows(ref, n, width)
            got, bare = np.abs(rows(full, n, width) - r).mean(), np.abs(rows(a.film, n, width) - r).mean()
            ok &= got < NOISE
            print(f"  frame {n:5d}: {got:5.2f}  ({bare:5.2f})")
        print(f"after a seek to frame {start}:")
        for j in (0, 1, 30, 119):
            got = np.abs(rows(seek, j, width) - rows(ref, start + j, width)).mean()
            ok &= got < NOISE
            print(f"  frame {start + j:5d}: {got:5.2f}")
    print("PASS · melt lays overlay.mov where make.py burns the bar, within encoder noise" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
