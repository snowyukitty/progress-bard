#!/usr/bin/env python3
"""Progress Bard | Export a project, a transparent still or movie, or a composited MP4."""

import argparse
import base64
import contextlib
from fractions import Fraction
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
HTML = HERE.parent / "index.html"
BRIDGE = HERE / "bridge.cjs"
PRESETS = {
    "folio": ("ink", "serif"), "tide": ("coast", "sans"), "signal": ("signal", "mono"),
    "blocks": ("coast", "sans"), "capsule": ("dusk", "sans"), "arrow": ("pop", "sans"),
    "rail": ("coast", "sans"), "cat": ("coast", "sans"), "paper": ("tea", "serif"),
    "news": ("navy", "sans"), "ticks": ("signal", "sans"), "line": ("ink", "sans"),
    "ring": ("dusk", "sans"),
}
POLICIES = ("auto", "han", "kanji", "emoji", "plain")
LANGUAGES = ("mixed", "zh-Hant", "ja", "en")


def ratio(value):
    try:
        return Fraction(value)
    except (ZeroDivisionError, ValueError) as exc:
        raise argparse.ArgumentTypeError("Use a number or fraction with a nonzero denominator.") from exc


def common_parser(description):
    ap = argparse.ArgumentParser(description=description, allow_abbrev=False)
    ap.add_argument("project", nargs="?", type=Path, help="JSON project, TXT timestamps or SRT/VTT captions. Omit for the demo")
    ap.add_argument("--dense", action="store_true", help="use the built-in 16-chapter multilingual example")
    ap.add_argument("--position", choices=["top", "bottom"])
    ap.add_argument("--compact", choices=POLICIES, help="compact label preference for tight chapter slots")
    ap.add_argument("--language", choices=LANGUAGES, help="label language hint (default mixed). Titles stay as written")
    ap.add_argument("--layout", choices=["time", "equal", "text"], help="segment widths by duration, equal shares or text")
    ap.add_argument("--labels", choices=["auto", "current", "none"], help="label visibility")
    ap.add_argument("--reduced-motion", action=argparse.BooleanOptionalAction, default=None,
                    help="override the project's reduced motion setting")
    ap.add_argument("--count", type=int, help="target chapter count for SRT/VTT (1 to 40, default 6)")
    ap.add_argument("-i", "--input", type=Path, help="local source video for MP4 composite")
    ap.add_argument("--duration", type=ratio, help="override total seconds, keeping chapter starts")
    ap.add_argument("--fit", action="store_true", help="scale chapter starts to fit source duration")
    ap.add_argument("--size", help="WIDTHxHEIGHT for MOV/PNG (default 1920x1080)")
    ap.add_argument("--fps", type=ratio, help="overlay frame rate, e.g. 30 or 30000/1001")
    ap.add_argument("--at", type=ratio, default=Fraction(0), help="PNG time or MOV clip start (seconds)")
    ap.add_argument("--length", type=ratio, help="MOV clip duration (seconds)")
    ap.add_argument("--codec", choices=["prores", "qtrle"], help="MOV codec (default prores)")
    ap.add_argument("--strip", type=int, help="encode only this many pixels at the chosen edge, then restore full frame")
    ap.add_argument("--engine", choices=["browser", "node"], default="browser")
    ap.add_argument("--browser", help="explicit Chromium executable path")
    return ap


def options():
    ap = common_parser(__doc__)
    ap.add_argument("-o", "--output", required=True, type=Path, help="output .png, .mov, .mp4, or .json")
    ap.add_argument("--style", choices=PRESETS)
    ap.add_argument("--palette", help="color palette, e.g. coast, ink, pop")
    ap.add_argument("--force", action="store_true", help="replace an existing output after successful encoding")
    a = ap.parse_args()
    a.kind = a.output.suffix.lower()
    if a.kind not in {".png", ".mov", ".mp4", ".json"}:
        ap.error("Choose a .png, .mov, .mp4 or .json output.")
    check_options(ap, a)
    a.output = a.output.absolute()
    for f in (a.input, a.project, HTML, BRIDGE, Path(__file__)):
        if f and a.output.resolve() == f.resolve():
            ap.error("Choose another path to protect the input and code files.")
    if os.path.lexists(a.output) and (not a.force or not a.output.is_file()):
        ap.error(f"Output already exists at {a.output}. Choose another path or use --force.")
    return a


def check_options(ap, a):
    if a.dense and a.project:
        ap.error("Choose either --dense or an input project.")
    if a.kind == ".json" and (a.at or a.size or a.strip is not None or a.fps is not None):
        ap.error("JSON saves project settings only. Omit --at, --size, --strip and --fps.")
    if a.count is not None and not (1 <= a.count <= 40 and a.project and a.project.suffix.lower() in {".srt", ".vtt"}):
        ap.error("--count requires an SRT or VTT file and a value from 1 to 40.")
    if bool(a.input) != (a.kind == ".mp4"):
        ap.error("An MP4 output requires -i SOURCE. Omit -i for all other formats.")
    if a.fit and (not a.input or a.duration is not None):
        ap.error("--fit requires -i and cannot be combined with --duration.")
    if a.input and (a.at or a.size):
        ap.error("MP4 uses the full source timeline and resolution. Omit --at and --size.")
    if a.kind != ".mov" and (a.length is not None or a.codec):
        ap.error("--length and --codec are only available for MOV.")
    if a.kind == ".png" and (a.strip is not None or a.fps is not None):
        ap.error("Omit --strip and --fps for PNG.")
    if a.browser and a.engine != "browser":
        ap.error("--browser requires --engine browser.")
    if a.fps is not None and a.fps <= 0:
        ap.error("--fps must be positive.")
    if a.duration is not None and a.duration <= 0:
        ap.error("--duration must be positive.")
    for f in (a.input, a.project, HTML, BRIDGE, Path(__file__)):
        if f and not f.is_file():
            ap.error(f"Cannot find {f}.")


def passthrough_timing():
    """Keep source frame timing. -fps_mode arrived in FFmpeg 5.1; 5.0 and older spell it -vsync."""
    try:
        help_text = subprocess.run(["ffmpeg", "-hide_banner", "-h", "long"], capture_output=True,
                                   text=True, errors="replace").stdout
    except OSError:
        help_text = ""
    return ["-fps_mode", "vfr"] if "-fps_mode" in help_text else ["-vsync", "vfr"]


def probe(path):
    cmd = [
        # Full stream and format sections: section names in -show_entries differ between
        # FFmpeg releases (stream_side_data is rejected by 5.0), the full output does not.
        "ffprobe", "-v", "error", "-select_streams", "V:0", "-of", "json",
        "-show_streams", "-show_format", str(path.resolve())
    ]
    data = json.loads(subprocess.check_output(cmd))
    if not data.get("streams"):
        raise ValueError("No video stream found.")
    s = data["streams"][0]
    rotation = next((item["rotation"] for item in s.get("side_data_list", []) if "rotation" in item),
                    int(float(s.get("tags", {}).get("rotate", 0) or 0)))
    if rotation % 90 or s.get("sample_aspect_ratio", "1:1") not in {"1:1", "0:1", "N/A"}:
        raise ValueError("Use square pixels and a multiple of 90 degrees for rotation.")
    if rotation % 180:
        s["width"], s["height"] = s["height"], s["width"]
    if s.get("color_transfer") in {"smpte2084", "arib-std-b67"} or "2020" in s.get("color_space", ""):
        raise ValueError("MP4 compositing requires SDR. Convert the source first or export a transparent MOV.")
    if "duration_ts" in s and "time_base" in s:
        s["seconds"] = Fraction(s["time_base"]) * int(s["duration_ts"])
    else:
        s["seconds"] = Fraction(s.get("duration") or data.get("format", {}).get("duration", "0"))
    if s["seconds"] <= 0:
        raise ValueError("Could not determine video duration.")
    try:
        s["fps"] = Fraction(s["avg_frame_rate"]).limit_denominator(100000)
    except (KeyError, ValueError, ZeroDivisionError):
        s["fps"] = Fraction(30)
    if s["fps"] <= 0:
        s["fps"] = Fraction(30)
    return s


@contextlib.contextmanager
def renderer(a):
    if a.engine == "node":
        cmd = ["node", str(BRIDGE), str(HTML)]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as p:
            def call(msg):
                p.stdin.write((json.dumps(msg, ensure_ascii=False, allow_nan=False) + "\n").encode())
                p.stdin.flush()
                if msg.get("raw"):
                    n = a.width * a.strip * 4
                    buf = p.stdout.read(n)
                    if len(buf) == n:
                        return buf
                else:
                    line = p.stdout.readline()
                    if line:
                        return json.loads(line)
                raise RuntimeError("Node rendering failed. Check the preceding error and your @napi-rs/canvas installation.")
            try:
                yield call
            finally:
                p.stdin.close()
        return
    try:
        from playwright.sync_api import sync_playwright, Error as PlaywrightError
    except ImportError as err:
        raise RuntimeError("Install Playwright or select --engine node.") from err
    with sync_playwright() as pw:
        exe = a.browser
        if not exe and not Path(pw.chromium.executable_path).is_file():
            exe = shutil.which("chromium") or shutil.which("google-chrome")
        try:
            browser = pw.chromium.launch(executable_path=exe, args=["--disable-gpu"])
            page = browser.new_page(offline=True)
            page.goto(HTML.as_uri())
            page.evaluate("async () => { await document.fonts.ready }")
            page.add_script_tag(path=str(BRIDGE))
            page.evaluate("""() => {
              window.drawFrame = makeFrameHandler(window.ProgressBard, (width,height) =>
                Object.assign(document.createElement('canvas'), {width,height}));
            }""")
            yield lambda msg: page.evaluate("msg => window.drawFrame(msg)", msg)
            browser.close()
        except PlaywrightError as err:
            raise RuntimeError(str(err).split("Call log:")[0].strip()) from err


def project(a, call):
    if not a.project:
        p = call({"op": "dense" if a.dense else "demo"})
    elif a.project.suffix.lower() in {".txt", ".srt", ".vtt"}:
        duration = a.duration or a.source.get("seconds")
        if not duration:
            raise ValueError("TXT, SRT and VTT require --duration SECONDS or -i SOURCE.")
        p = call({"op": "demo"})
        p["duration"] = float(duration)
        action = "parse" if a.project.suffix.lower() == ".txt" else "draft"
        p["chapters"] = call(dict(op=action, text=a.project.read_text("utf-8-sig"),
                                  duration=float(duration), count=a.count or 6))
        if action == "draft":
            print(f"Drafted {len(p['chapters'])} chapters. Review their titles and timing.", file=sys.stderr)
    else:
        p = json.loads(a.project.read_text("utf-8-sig"))
    if not isinstance(p, dict) or not isinstance(p.get("chapters"), list) or not p["chapters"]:
        raise ValueError("The project must contain a nonempty chapters array.")
    if a.duration is not None:
        p["duration"] = float(a.duration)
    elif "duration" not in p and a.input:
        p["duration"] = float(a.source["seconds"])
    duration = p.get("duration")
    if type(duration) not in (int, float) or not math.isfinite(duration) or duration <= 0:
        raise ValueError("Project duration must be a positive number of seconds.")
    prev = -1
    for i, ch in enumerate(p["chapters"], 1):
        t = ch.get("start") if isinstance(ch, dict) else None
        if type(t) not in (float, int) or not prev < t < duration or (i == 1 and t != 0):
            raise ValueError(f"Invalid chapter {i}. Starts must begin at 0, increase strictly and precede the end.")
        if not isinstance(ch.get("title"), str) or not ch["title"].strip():
            raise ValueError(f"Missing chapter {i} title.")
        for key in ("short", "han", "kanji", "emoji"):
            if ch.get(key) is not None and not isinstance(ch[key], str):
                raise ValueError(f"Chapter {i} field {key} must be text.")
        prev = t
    a.total = a.duration or Fraction(str(duration))
    if a.input:
        src = a.source["seconds"]
        if a.fit:
            for ch in p["chapters"]:
                ch["start"] *= float(src / a.total)
            p["duration"] = float(src)
        elif abs(a.total - src) > 1 / a.source["fps"]:
            raise ValueError(f"Project length {duration:g}s differs from source {float(src):.5f}s. Use --fit to scale timestamps or --duration to set the end time.")
        a.total = src
    p.setdefault("type", "blocks")
    p.setdefault("compact", "plain" if p.get("version")==1 else "auto")
    p.setdefault("language", "mixed")
    for key, value in [("type", a.style), ("palette", a.palette), ("position", a.position),
                       ("language", a.language), ("compact", a.compact), ("layout", a.layout),
                       ("labels", a.labels), ("reducedMotion", a.reduced_motion)]:
        if value is not None:
            p[key] = value
    for key, allowed in (("compact", POLICIES), ("language", LANGUAGES)):
        if p[key] not in allowed:
            raise ValueError(f"Project field {key} must be one of {', '.join(allowed)}.")
    json.dumps(p, allow_nan=False)
    call(dict(op="check", project=p))
    return p


def ffmpeg(a, destination):
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y"]
    if a.input:
        cmd += ["-i", str(a.input.resolve())]
    if a.engine == "node":
        cmd += ["-f", "rawvideo", "-pixel_format", "rgba", "-video_size", f"{a.width}x{a.strip}"]
    else:
        cmd += ["-f", "image2pipe", "-vcodec", "png"]
    cmd += ["-framerate", str(a.fps), "-i", "pipe:0"]
    if a.input:
        matrix = "scale=out_color_matrix=bt709," if a.source.get("color_space") == "bt709" else ""
        filters = (f"[1:v]{matrix}format=yuva444p[bar];"
                   f"[0:{a.source['index']}][bar]overlay=0:{a.y}:format=yuv444:alpha=straight,format=yuv420p[out]")
        cmd += ["-filter_complex", filters, "-map", "[out]", "-map", "0:a:0?",
                "-c:v", "libx264", "-crf", "17", "-preset", "medium", *passthrough_timing(),
                "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"]
    else:
        filters = ["format=rgba"]
        if a.strip < a.height:
            filters += [f"pad=iw:{a.height}:0:{a.y}:black@0"]
        if a.codec == "qtrle":
            cmd += ["-vf", ",".join(filters), "-c:v", "qtrle", "-pix_fmt", "argb"]
        else:
            filters += ["scale=out_color_matrix=bt709", "format=yuva444p10le"]
            cmd += ["-vf", ",".join(filters), "-c:v", "prores_ks", "-profile:v", "4444",
                    "-alpha_bits", "16", "-colorspace", "bt709"]
    return cmd + [str(destination)]


def export(a, call, destination, p, initialize=True):
    if a.kind == ".json":
        destination.write_text(json.dumps(p, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return
    if a.at < 0 or a.at > a.total:
        raise ValueError("--at falls outside the timeline.")
    if initialize:
        a.y = 0 if p.get("position") == "top" else a.height - a.strip
        call(dict(op="init", project=p, width=a.width, height=a.height, strip=a.strip, y=a.y))
    if a.kind == ".png":
        destination.write_bytes(base64.b64decode(call(dict(op="frame", time=float(a.at))), validate=True))
        return
    length = a.total - a.at if a.length is None else a.length
    if length <= 0 or a.at + length > a.total:
        raise ValueError("Select a positive clip length that ends within the timeline.")
    count = math.ceil(length * a.fps)
    print(f"{a.width}x{a.height} | {a.fps} fps | {count} frames | {a.engine}", file=sys.stderr)
    raw = a.engine == "node"
    start = last = time.monotonic()
    with subprocess.Popen(ffmpeg(a, destination), stdin=subprocess.PIPE) as proc:
        try:
            for i in range(count):
                frame = call(dict(op="frame", time=float(a.at + i / a.fps), raw=raw))
                proc.stdin.write(frame if raw else base64.b64decode(frame, validate=True))
                now = time.monotonic()
                if now - last >= 2 or i + 1 == count:
                    last = now
                    print(f"\r{i+1}/{count} frames | {(i+1) / max(now-start, .001):.1f} frames/s", end="", file=sys.stderr, flush=True)
            proc.stdin.close()
            if proc.wait():
                raise RuntimeError("FFmpeg exited with an encoding error.")
        except BaseException:
            if proc.poll() is None:
                proc.kill()
            raise
        finally:
            print(file=sys.stderr)


def setup(a):
    a.source = probe(a.input) if a.input else {}
    if a.input:
        a.width, a.height = a.source["width"], a.source["height"]
    else:
        try:
            a.width, a.height = map(int, (a.size or "1920x1080").lower().split("x"))
        except ValueError as exc:
            raise ValueError("Expected --size WIDTHxHEIGHT, e.g. 1920x1080.") from exc
    if min(a.width, a.height) <= 0 or (a.input and (a.width % 2 or a.height % 2)):
        raise ValueError("Use positive dimensions. MP4 also requires an even width and height.")
    a.fps = a.fps or a.source.get("fps", Fraction(30))
    a.strip = a.height if a.strip is None else a.strip
    if not 0 < a.strip <= a.height:
        raise ValueError("--strip must be between 1 and the frame height.")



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
    setup(a)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    # Same-device staging keeps the previous file intact until successful encoding.
    with tempfile.TemporaryDirectory(dir=a.output.parent, prefix=".render-") as folder:
        tmp = Path(folder) / ("result" + a.kind)
        with renderer(a) as call:
            export(a, call, tmp, project(a, call))
        if not tmp.stat().st_size:
            raise RuntimeError("No output data was produced.")
        if a.force:
            os.replace(tmp, a.output)
        else:
            try:
                os.link(tmp, a.output)
            except FileExistsError:
                raise
            except OSError:
                with tmp.open("rb") as src, a.output.open("xb") as dst:
                    shutil.copyfileobj(src, dst)
    print(a.output)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("Export canceled.")
    except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError, OverflowError) as exc:
        sys.exit(f"Export failed. {exc}")
