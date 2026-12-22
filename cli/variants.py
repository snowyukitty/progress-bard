#!/usr/bin/env python3
"""Progress Bard | Render a comparison set in one offline browser or Node session."""

from fractions import Fraction
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import render


def options():
    ap = render.common_parser(__doc__)
    ap.set_defaults(style=None, palette=None)
    ap.add_argument("--out", required=True, type=Path, help="new or empty output folder")
    ap.add_argument("--only", nargs="+", choices=render.PRESETS, default=list(render.PRESETS),
                    help="styles to include, in order (default all)")
    ap.add_argument("--format", choices=["json", "png", "mov", "mp4"], default="png")
    ap.add_argument("--match", action="store_true", help="keep the project font, palette and custom colors")
    ap.add_argument("--compare-compact", nargs="+", choices=render.POLICIES, metavar="POLICY",
                    help="compare several policies in separate folders, e.g. han kanji emoji")
    ap.add_argument("--at-chapters", action="store_true", help="render one PNG at each chapter start")
    ap.add_argument("--manifest", action="store_true", help="save paths and effective options to manifest.json")
    a = ap.parse_args()
    a.kind = "." + a.format
    render.check_options(ap, a)
    if a.compare_compact and a.compact:
        ap.error("Choose either --compact or --compare-compact.")
    if a.at_chapters and (a.at or a.format != "png"):
        ap.error("--at-chapters renders PNGs at chapter boundaries. Omit --at and use --format png.")
    if a.out.exists() and (not a.out.is_dir() or any(a.out.iterdir())):
        ap.error("Choose a new or empty output folder.")
    a.only = list(dict.fromkeys(a.only))
    return a


def variant(base, name, policy, match):
    p = {**base, "type": name, "compact": policy}
    if not match:
        p["palette"], p["font"] = render.PRESETS[name]
        p["chapters"] = [{k: v for k, v in ch.items() if k != "color"} for ch in base["chapters"]]
    return p


def generate(a, call, folder):
    base = render.project(a, call)
    policies = list(dict.fromkeys(a.compare_compact or [base["compact"]]))
    times = [Fraction(str(ch["start"])) for ch in base["chapters"]] if a.at_chapters else [a.at]
    count = len(times) * len(policies) * len(a.only)
    print(f"Progress Bard | {count} {a.format.upper()} exports | {a.engine}", file=sys.stderr)
    entries, plans = [], {}
    for policy in policies:
        for name in a.only:
            p = variant(base, name, policy, a.match)
            call(dict(op="check", project=p))
            for i, t in enumerate(times, 1):
                a.at = t
                key = f"{policy}/{name}" if a.compare_compact else name
                stem = Path(key)
                if a.at_chapters:
                    stem /= f"{i:03d}"
                relative = stem.with_suffix(a.kind)
                dest = folder / relative
                dest.parent.mkdir(parents=True, exist_ok=True)
                render.export(a, call, dest, p, initialize=i == 1)
                if not dest.stat().st_size:
                    raise RuntimeError(f"Empty output for {relative}.")
                entry = dict(path=relative.as_posix(), style=name, compact=policy, language=p["language"],
                             palette=p.get("palette", "coast"), font=p.get("font", "sans"))
                if a.manifest and a.format != "json":
                    if i == 1:
                        plans[key] = call({"op": "plan"})
                    entry["labelPlan"] = key
                if a.format in ("png", "mov"):
                    entry["at"] = float(t)
                if a.at_chapters:
                    entry["chapter"] = i
                entries.append(entry)
                if i == len(times):
                    print(f"[{len(entries)}/{count}] {relative}", file=sys.stderr)
    if a.manifest:
        data = dict(tool="progress-bard", format=a.format, engine=a.engine,
                    duration=float(a.total), match=a.match, files=entries)
        if a.format != "json":
            data.update(width=a.width, height=a.height, labelPlans=plans)
        if a.format in ("mov", "mp4"):
            data.update(overlayFps=str(a.fps), length=float(a.length or (a.total - a.at)))
        (folder / "manifest.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                                               encoding="utf-8")
    return entries


def publish(folder, out):
    # Stage every render before publication so failed jobs leave no partial previews.
    if not out.exists():
        folder.rename(out)
        return
    if any(out.iterdir()):
        raise FileExistsError(f"Output folder is no longer empty. {out}")
    for path in folder.rglob("*"):
        if path.is_file():
            dest = out / path.relative_to(folder)
            dest.parent.mkdir(parents=True, exist_ok=True)
            with path.open("rb") as src, dest.open("xb") as dst:
                shutil.copyfileobj(src, dst)



def utf8_console():
    """Paths and titles here are often CJK. A pipe or file has no code page, so it gets UTF-8;
    an interactive console keeps its own encoding and shows what it cannot draw as escapes,
    instead of crashing or printing mojibake."""
    for stream in (sys.stdout, sys.stderr):
        if not hasattr(stream, "reconfigure"):
            continue
        if stream.isatty():
            stream.reconfigure(errors="backslashreplace")
        else:
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")

def main():
    utf8_console()
    a = options()
    render.setup(a)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=a.out.parent, prefix=".progress-bard-") as tmp:
        folder = Path(tmp) / "batch"
        folder.mkdir()
        with render.renderer(a) as call:
            entries = generate(a, call, folder)
        publish(folder, a.out)
    for item in entries:
        print((a.out / item["path"]).absolute())


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("Batch canceled.")
    except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError, OverflowError) as exc:
        sys.exit(f"Batch failed. {exc}")
