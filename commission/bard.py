#!/usr/bin/env python3
"""Prepare an offline Progress Bard job, inspect a scene, open it on the desk, render or deliver a master."""
import argparse
import base64
import contextlib
import os
import random
import urllib.parse
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from fractions import Fraction
from PIL import Image, ImageDraw, ImageFont, ImageOps, __version__ as PIL_VERSION
from score import Score, check_project, num, require, start_worker, worker_frame

HERE = Path(__file__).resolve().parent
VERSION = "0.3.0"
FF = ["ffmpeg","-hide_banner","-nostdin","-v","error"]
LOCAL = ["-protocol_whitelist","file","-format_whitelist","mov,matroska,webm,avi,mpeg,mpegts,flv,ogg,mxf"]
BUDGET = 96


def read(path, maximum=2_000_000):
    require(path.is_file() and path.stat().st_size <= maximum, f"missing or oversized file: {path}")
    return path.read_text(encoding="utf-8-sig")


def load(path, maximum=2_000_000):
    return json.loads(read(path, maximum))


def save(path, content):
    path.write_text(json.dumps(content, ensure_ascii=False, indent=2, allow_nan=False)+"\n", encoding="utf8", newline="\n")


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(2**20), b""):
            h.update(chunk)
    return h.hexdigest()


@contextlib.contextmanager
def stage(path, directory=True):
    require(not path.exists() and not path.is_symlink(), f"choose a fresh output path, {path} already exists")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as td:
        target = Path(td)/path.name
        if directory:
            target.mkdir()
        yield target
        require(not path.exists() and not path.is_symlink(), "output appeared during render")
        publish(target, path)


def publish(target, path, attempts=12):
    """Rename the finished output into place. On Windows a scanner or indexer may still hold a
    file that was just written, and the rename is refused for a moment: wait and try again."""
    for n in range(attempts):
        try:
            target.rename(path)
            return
        except PermissionError:
            if n == attempts - 1 or path.exists():
                raise
            time.sleep(0.05 * 2 ** min(n, 5))


def run(args):
    p = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=90)
    require(p.returncode == 0, p.stderr.decode(errors="replace")[-1500:])
    return p.stdout


def probe(path):
    require(path.is_file(), "a local source movie is required")
    # Full stream JSON instead of -show_entries section names, which differ between FFmpeg releases.
    result = json.loads(run(["ffprobe","-v","error",*LOCAL,"-select_streams","V:0",
            "-show_streams","-show_format","-of","json",str(path.resolve())]))
    require(result.get("streams"), "no video stream found")
    v = result["streams"][0]
    w, h = v["width"], v["height"]
    turns = [s.get("rotation",0) for s in v.get("side_data_list", [])]
    turns.append(v.get("tags",{}).get("rotate",0))
    if any((int(float(r))//90)%2 for r in turns):
        w, h = h, w
    fps = v.get("avg_frame_rate","")
    require(fps and fps != "0/0", "source has no usable average frame rate")
    hz = float(Fraction(fps))
    num(hz, .01, 1000, "source fps")
    dur = float(v.get("duration") or result["format"]["duration"])
    num(dur, .001, 86400, "source duration")
    return {"filename":path.name, "sha256":digest(path), "width":w, "height":h, "fps":fps, "duration":dur}


def cues(path):
    source = read(path, 5_000_000)
    rows = []
    def seconds(code):
        value = 0.
        for part in code.replace(",",".").split(":"):
            value = value*60+float(part)
        return num(value,0,1e7,"subtitle time")
    for block in re.split(r"\n\s*\n", source.strip()):
        lines = block.splitlines()
        for j, line in enumerate(lines):
            if "-->" not in line:
                continue
            left, right = line.split("-->",1)
            a = seconds(left.strip())
            b = seconds(right.strip().split()[0])
            require(b>a, f"invalid caption at {a:.3f}s")
            rows.append({"start":a,"end":b,"text":" ".join(lines[j+1:])})
            break
    require(0 < len(rows) <= 100000, "expected 1 to 100000 SRT or VTT cues")
    return sorted(rows, key=lambda cue: cue["start"])


def sample_plan(project, fps, limit):
    # All times are clip-relative. Frame request times may differ from source PTS.
    d = project["duration"]
    starts = [c["start"] for c in project["chapters"]] + [d]
    step = 1/fps
    picks = {}
    def add(t, reason):
        if len(picks) < limit:
            picks.setdefault(round(min(max(0,d-step),max(0,t)),6), []).append(reason)
    add(0,"opening")
    add(d,"tail")
    add(d/2,"middle")
    changes = list(range(1,len(starts)-1))
    count = min(len(changes), (limit-len(picks))//2)
    if count == 1:
        changes = [changes[len(changes)//2]]
    elif count:
        changes = [changes[round(i*(len(changes)-1)/(count-1))] for i in range(count)]
    else:
        changes = []
    for i in changes:
        add(starts[i]-min(2*step,.5*(starts[i]-starts[i-1])),f"before {i+1}")
        add(starts[i], f"chapter {i+1}")
    spans = [(a,b) for a,b in zip(starts,starts[1:])]
    for a,b in sorted(spans, key=lambda ab:ab[1]-ab[0]):
        add((a+b)/2, "interior")
    for _ in range(limit):
        if len(picks) >= limit or len(picks) < 2:
            break
        ts = sorted(picks)
        a,b = max(zip(ts,ts[1:]), key=lambda x:x[1]-x[0])
        if b-a < 2*step:
            break
        add((a+b)/2, "coverage")
    return [{"time":t, "reason":picks[t]} for t in sorted(picks)]


def sample(path, at, step):
    for t in (at, max(0, at-max(.25, 2*step)), 0):
        raw = run(FF+["-ss",f"{t:.8f}",*LOCAL,"-i",str(path.resolve()),"-map","0:V:0",
                      "-an","-sn","-dn","-frames:v","1","-vf",
                      "scale=960:960:force_original_aspect_ratio=decrease:flags=lanczos,setsar=1",
                      "-f","image2pipe","-c:v","png","pipe:1"])
        if raw:
            return Image.open(BytesIO(raw)).convert("RGB"), t
    raise ValueError(f"could not decode frame near {at}s")


def write_sheets(folder, name, rows):
    for start in range(0, len(rows), 12):
        chunk = rows[start:start+12]
        landscape = chunk[0][0].width >= chunk[0][0].height
        tw, th, n = (480,270,3) if landscape else (270,480,4)
        columns = min(n, len(chunk))
        sheet = Image.new("RGB", (16+columns*(tw+16), 16+math.ceil(len(chunk)/n)*(th+48)), "#13151a")
        draw = ImageDraw.Draw(sheet)
        font = ImageFont.load_default(size=15)
        for j,(img,label) in enumerate(chunk):
            tile = ImageOps.contain(img,(tw,th),Image.Resampling.LANCZOS)
            x,y = 16+j%n*(tw+16),16+j//n*(th+48)
            sheet.paste(tile, (x+(tw-tile.width)//2,y+(th-tile.height)//2))
            draw.text((x+2,y+th+8),label,fill="#f2eed6",font=font)
        sheet.save(folder/f"{name}-{1+start//12:02d}.png")


def prepare(a, out):
    project = check_project(load(a.project))
    src = probe(a.video)
    fps = float(Fraction(src["fps"]))
    require(abs(src["duration"]-project["duration"]) <= max(.01,1.1/fps),
            "source and project differ by more than one frame. Check the edit and project duration.")
    save(out/"project.json",project)
    if a.captions:
        save(out/"captions.json",cues(a.captions))
    if a.notes:
        (out/"notes.txt").write_text(read(a.notes, 64000),encoding="utf8", newline="\n")
    (out/"frames").mkdir()
    plan = sample_plan(project, fps, num(a.samples,5,BUDGET,"samples"))
    sheet = []
    # Each sample is its own FFmpeg seek; run them side by side, keep the plan's order.
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(min(8, os.cpu_count() or 1)) as threads:
        grabbed = list(threads.map(lambda row: sample(a.video, row["time"], 1/fps), plan))
    for j, (row, (img, at)) in enumerate(zip(plan, grabbed)):
        frame = out/"frames"/f"{j:03d}.png"
        img.save(frame)
        row.update(file=frame.relative_to(out).as_posix(), sha256=digest(frame), seek=at)
        sheet.append((img,f"{j:03d}   {at:.3f}s   {' / '.join(row['reason'])[:36]}"))
    write_sheets(out,"source",sheet)
    save(out/"manifest.json",dict(version=1,source=src,samples=plan,
        project_sha256=digest(out/"project.json"), captions=bool(a.captions), notes=bool(a.notes),
        inspection="Sparse requested video seek times, no audio. Verify cuts on the original.",
        capabilities=["offline arithmetic scene v1","RGBA PNG","qtrle MOV","silent MP4 proof"]))
    shutil.copyfile(HERE/"AUTHOR.md",out/"AUTHOR.md")
    brief=HERE.parent/"FILM-COMMISSION.md"
    if brief.is_file():
        shutil.copyfile(brief,out/"FILM-COMMISSION.md")
    shutil.copyfile(HERE/"README.md",out/"LANGUAGE.md")


def get_job(job, scene, font, face, emoji=None):
    manifest = load(job/"manifest.json")
    require(manifest.get("version") == 1 and 1 <= len(manifest["samples"]) <= BUDGET,
            "invalid or unsupported job manifest")
    require(digest(job/"project.json")==manifest["project_sha256"],"project changed, prepare a new job")
    score = Score(load(job/"project.json"),load(scene,128000),font,face,emoji)
    return manifest, score


def backgrounds(image):
    for color in ("#000000","#ffffff"):
        matte = Image.new("RGBA",image.size,color)
        matte.alpha_composite(image)
        yield matte.convert("RGB")


def review(a, out, manifest, score):
    pairs, mats, gray, report = [],[],[],[]
    for j,row in enumerate(manifest["samples"]):
        file = a.job/"frames"/f"{j:03d}.png"
        require(digest(file)==row["sha256"],f"frame {j} changed, prepare again")
        with Image.open(file) as raw:
            require(max(raw.size)<=960, "unexpected frame dimensions")
            base = raw.convert("RGBA")
        at = row["seek"]
        overlay, k, issues = score.frame(at,*base.size)
        alpha = overlay.getchannel("A")
        bounds = alpha.getbbox()
        counted = sum(alpha.histogram()[16:])/(base.width*base.height)
        if not bounds:
            issues.append("fully transparent frame")
        if counted > .22:
            issues.append("over 22% of frame has alpha >= 16")
        result = Image.alpha_composite(base,overlay).convert("RGB")
        label = f"{j:03d}    {at:.3f}s    CH {k+1:02d}    {100*counted:.1f}% ink"
        pairs.append((result,label))
        gray.append((ImageOps.grayscale(result).convert("RGB"),label))
        if j in (0,len(manifest["samples"])//2,len(manifest["samples"])-1):
            for name,matte in zip(("black","white"),backgrounds(overlay)):
                mats.append((matte,f"{name}     {at:.3f}s     CH {k+1:02d}"))
            overlay.save(out/f"alpha-{j:03}.png")
        report.append(dict(time=at,chapter=k+1,alpha_box=bounds,coverage=round(counted,5),
                           rgba_sha256=hashlib.sha256(overlay.tobytes()).hexdigest(),warnings=issues))
    write_sheets(out,"film",pairs)
    write_sheets(out,"gray",gray)
    write_sheets(out,"mattes",mats)
    shutil.copyfile(a.scene,out/"scene.json")
    save(out/"audit.json", {"scene_sha256":digest(out/"scene.json"), "project_sha256":manifest["project_sha256"],
        "font":score.font.name,"face":score.face,"font_sha256":score.font_hash,"Pillow":PIL_VERSION,
        "scene_version":score.version,"emoji_font":score.emoji.name if score.emoji else None,
        "emoji_font_sha256":score.emoji_hash,
        "review":"Sampled pixels only. Inspect motion, glyphs, legibility and occlusion manually.",
        "samples":report,"warnings":sorted({w for x in report for w in x["warnings"]})})


def frame_stream(score, times, width, height, workers=None):
    """RGBA bytes of each requested frame, in order. Long renders use several cores: each worker
    builds its own Score from the same project, scene and font, so the bytes are the ones a single
    process would draw. At most three frames per worker wait in memory. If worker processes cannot
    start (some embedded or frozen interpreters), the rest is drawn here, one frame at a time."""
    cores = os.cpu_count() or 1
    workers = workers or int(os.environ.get("PROGRESS_BARD_WORKERS", 0)) or min(max(1, cores-1), 12, len(times)//48)
    # A spawned worker re-imports the main script; a main read from stdin or a string cannot be.
    main = getattr(sys.modules.get("__main__"), "__file__", None)
    if main is not None and not Path(main).is_file():
        workers = 1
    done = 0
    if workers >= 2:
        import collections
        import multiprocessing
        from concurrent.futures import ProcessPoolExecutor, TimeoutError as FutureTimeout
        from concurrent.futures.process import BrokenProcessPool
        pool = ProcessPoolExecutor(workers, multiprocessing.get_context("spawn"), start_worker, (score.args,))
        pending = collections.deque()
        try:
            upcoming = iter(enumerate(times))
            def submit():
                for _, t in upcoming:
                    pending.append(pool.submit(worker_frame, (t, width, height)))
                    return
            for _ in range(3*workers):
                submit()
            first = True
            while pending:
                # A worker that dies while starting can leave the pool waiting forever on Windows.
                data = pending.popleft().result(timeout=300 if first else None)
                first = False
                submit()
                done += 1
                yield data
        except (BrokenProcessPool, FutureTimeout, TimeoutError):
            print("Progress Bard: parallel rendering unavailable here; continuing in one process.", file=sys.stderr)
            for proc in list(getattr(pool, "_processes", {}).values()):
                proc.kill()
        finally:
            for f in pending:
                f.cancel()
            pool.shutdown(wait=not pending, cancel_futures=True)
    for t in times[done:]:
        yield score.frame(t, width, height)[0].tobytes()


def render(a,out,manifest,score,also=()):
    """Write one output; `also` names more movie outputs encoded from the same rendered frames."""
    src = manifest["source"]
    kind = out.suffix.lower()
    require(kind in (".png",".mov",".mp4"), "use a .png, .mov or .mp4 output path")
    width,height = (src["width"],src["height"]) if not a.size else map(int,a.size.lower().split("x"))
    require(16<=width<=4096 and 16<=height<=4096 and width*height<=9000000, "use 16 to 4096 px per side and up to 9 megapixels")
    at = float(num(a.at,0,score.duration,"start time"))
    if kind==".png":
        image,k,warnings = score.frame(at,width,height)
        image.save(out)
        if warnings:
            print(" / ".join(warnings),file=sys.stderr)
        return
    score.frame(at,width,height)  # validates the scene at the first frame before any encoder starts
    rate = Fraction(a.fps or src["fps"]).limit_denominator(1001000)
    fps = num(float(rate),.1,120,"fps")
    length = score.duration-at if a.length is None else num(a.length,.000001,score.duration,"length")
    require(0<length<=score.duration-at+1e-7,"clip ends beyond the project")
    frames = max(1,math.ceil(fps*length-1e-7))
    require(frames<=500000, "limit each render to 500000 frames")
    raw = ["-f","rawvideo","-pix_fmt","rgba","-s",f"{width}x{height}","-framerate",str(rate),"-i","pipe:0"]
    def command(target):
        if target.suffix.lower()==".mov":
            return FF+raw+["-an","-c:v","qtrle","-pix_fmt","argb"]
        require(target.suffix.lower()==".mp4", "use a .mov or .mp4 output path")
        require(a.video and digest(a.video)==src["sha256"],"a proof requires --video matching the prepared original")
        require(width%2==0 and height%2==0,"MP4 proof requires even dimensions")
        require(abs(width/height-src["width"]/src["height"])<=.005,"match the source aspect ratio for MP4 proof")
        graph = (f"[0:V:0]fps={rate},scale={width}:{height},setsar=1,setpts=PTS-STARTPTS[bg];"
                 "[bg][1:v]overlay=shortest=1:format=auto,format=yuv420p[proof]")
        return FF+["-ss",str(at),*LOCAL,"-i",str(a.video.resolve()),*raw,"-filter_complex",graph,
                   "-map","[proof]","-an","-c:v","libx264","-crf","16","-preset","fast","-movflags","+faststart"]
    targets = [out, *also]
    times = [at+i/fps for i in range(frames)]
    with contextlib.ExitStack() as stack:
        procs = []
        for target in targets:
            err = stack.enter_context(tempfile.TemporaryFile())
            procs.append((subprocess.Popen([*command(target),"-frames:v",str(frames),str(target.resolve())],
                                           stdin=subprocess.PIPE,stderr=err), err))
        try:
            open_ = [p for p, _ in procs]
            for data in frame_stream(score, times, width, height):
                for p in list(open_):
                    try:
                        p.stdin.write(data)
                    except BrokenPipeError:
                        open_.remove(p)
                if not open_:
                    break
            for p, err in procs:
                with contextlib.suppress(BrokenPipeError):
                    p.stdin.close()
            for p, err in procs:
                status = p.wait(timeout=300)
                err.seek(0)
                require(status==0,err.read(3000).decode(errors="replace") or "encoder failed")
        finally:
            for p, _ in procs:
                if p.poll() is None:
                    p.kill()
                    p.wait()
                with contextlib.suppress(BrokenPipeError):
                    p.stdin.close()
    for target in targets:
        result=json.loads(run(["ffprobe","-v","error","-select_streams","v:0","-of","json",
                      "-show_entries","stream=codec_name,pix_fmt,width,height,nb_frames",str(target.resolve())]))["streams"][0]
        actual = int(result["nb_frames"])
        require((result["width"],result["height"])==(width,height), "encoder changed frame geometry")
        if target.suffix.lower()==".mov":
            require(result["codec_name"]=="qtrle" and result["pix_fmt"]=="argb" and actual==frames,
                    "master verification failed: expected qtrle ARGB and exact frame count")
        elif actual != frames:
            print(f"Proof has {actual} of {frames} requested frames. Inspect source timing.",file=sys.stderr)


def shown(path):
    """A path as a receipt prints it: relative to the working directory the replay runs from when it
    lies inside it, otherwise with the home directory written as ~, so a receipt never carries the
    user's name or a temporary folder's."""
    path = Path(path).absolute()
    try:
        return path.relative_to(Path.cwd()).as_posix()
    except ValueError:
        pass
    try:
        return "~/" + path.relative_to(Path.home()).as_posix()
    except ValueError:
        return path.as_posix()


def host_identity():
    return {"progress_bard": VERSION, "bard.py": digest(HERE/"bard.py"), "score.py": digest(HERE/"score.py"),
            "Pillow": PIL_VERSION, "ffmpeg": run(["ffmpeg","-version"]).decode(errors="replace").splitlines()[0]}


def desk(a, out):
    """Write one self-contained offline page: the takes over the film, live, with creator controls."""
    manifest = load(a.job/"manifest.json")
    require(manifest.get("version") == 1, "invalid or unsupported job manifest")
    require(digest(a.job/"project.json")==manifest["project_sha256"],"project changed, prepare a new job")
    project = load(a.job/"project.json")
    src = manifest["source"]
    takes, font_path = [], None
    for path in a.scenes:
        text = read(path, 128000)
        try:
            score = Score(project, json.loads(text), a.font, a.face, a.emoji_font)
            font_path = font_path or score.font
        except (ValueError, TypeError, json.JSONDecodeError) as e:
            print(f"warning: {path} does not validate on the host: {e}", file=sys.stderr)
        scene = json.loads(text)
        label = scene.get("name") or path.stem
        takes.append({"label": path.stem if len(label) > 48 else label, "path": path.as_posix(), "text": text})
    require(takes, "give at least one scene")
    font_path = font_path or __import__("score").font_file(a.font)
    family, style = ImageFont.truetype(str(font_path), 20, index=a.face).getname()
    weight = next((w for key, w in (("thin",100),("extralight",200),("light",300),("semilight",350),("medium",500),
                   ("semibold",600),("demibold",600),("bold",700),("black",900)) if key in style.lower().replace(" ","")), 400)
    frames = []
    for j, row in enumerate(manifest["samples"]):
        with Image.open(a.job/"frames"/f"{j:03d}.png") as im:
            buf = BytesIO()
            im.convert("RGB").save(buf, "JPEG", quality=84)
        frames.append({"time": row["seek"], "src": "data:image/jpeg;base64,"+base64.b64encode(buf.getvalue()).decode()})
    video = None
    if a.video:
        require(a.video.is_file(), f"film not found: {a.video}")
        if a.check_film:
            require(digest(a.video)==src["sha256"], "this film is not the prepared original")
        rel = os.path.relpath(a.video.resolve(), a.output.resolve().parent)
        video = urllib.parse.quote(Path(rel).as_posix())
    width, height = (src["width"], src["height"]) if not a.size else map(int, a.size.lower().split("x"))
    font_arg = f' --font "{Path(font_path).as_posix()}" --face {a.face}'
    extra = (f" --size {a.size}" if a.size else "") + (f" --fps {a.fps}" if a.fps else "")
    video_arg = f' --video "{a.video.as_posix()}"' if a.video else ""
    data = {
        "version": VERSION, "title": a.title or Path(src["filename"]).stem, "job": a.job.as_posix(),
        "film": dict(src, src=video), "project": project, "master": [width, height],
        "font": {"family": family, "style": style, "weight": weight, "file": Path(font_path).name,
                 "local": [f"{family} {style}", family] if style.lower() != "regular" else [family],
                 "css": f'"{family}"'},
        "candidates": takes, "frames": frames, "start": a.at,
        "commands": {"deliver": f"python commission/bard.py deliver {a.job.as_posix()} {{SCENE}} -o {{OUT}}{font_arg}{extra}{video_arg}"},
    }
    page = read(HERE/"desk.html", 400000)
    engine = read(HERE/"scene.js", 400000)
    require("</script" not in engine.lower(), "scene.js must not contain a closing script tag")
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    page = page.replace("/*@SCENE_JS@*/", engine).replace("/*@DATA@*/null", blob)
    out.write_text(page, encoding="utf8", newline="\n")


def decoded_frame(movie, n, rate, size):
    """Decode exactly frame n of a constant-rate movie to RGBA bytes."""
    t = (n - .25) / rate
    raw = run(FF+["-ss", f"{max(0., float(t)):.9f}", *LOCAL, "-i", str(movie.resolve()), "-frames:v", "1",
                  "-f", "rawvideo", "-pix_fmt", "rgba", "pipe:1"])
    require(len(raw) == size[0]*size[1]*4, f"could not decode frame {n}")
    return raw


def deliver(a, out, manifest, score):
    """Review, master, terminal still and a frame-exact decode check, with a receipt. Returns pass/fail."""
    import argparse as _ap
    src = manifest["source"]
    width, height = (src["width"], src["height"]) if not a.size else map(int, a.size.lower().split("x"))
    rate = Fraction(a.fps or src["fps"]).limit_denominator(1001000)
    base = dict(job=a.job, scene=a.scene, video=None, size=f"{width}x{height}", fps=str(rate), at=0.0, length=None)
    review_dir = out/"review"
    review_dir.mkdir()
    review(_ap.Namespace(**base), review_dir, manifest, score)
    master = out/"master.mov"
    # The master and the proof are encoded from one pass of rendered frames.
    render(_ap.Namespace(**dict(base, video=a.video)), master, manifest, score,
           also=[out/"proof.mp4"] if a.video else [])
    still = out/"terminal.png"
    render(_ap.Namespace(**dict(base, at=score.duration)), still, manifest, score)
    frames = max(1, math.ceil(float(rate)*score.duration-1e-7))
    checks = {0: ["first frame"], frames-1: ["last frame"]}
    for j, ch in enumerate(score.chapters[1:], 2):
        n = math.ceil(ch["start"]*rate-1e-7)
        for m, why in ((n-1, f"before chapter {j}"), (n, f"chapter {j} start"), (n+1, f"after chapter {j} start")):
            if 0 <= m < frames:
                checks.setdefault(m, []).append(why)
    rnd = random.Random(digest(a.scene))
    for _ in range(3):
        checks.setdefault(rnd.randrange(frames), []).append("random seek")
    rows, ok = [], True
    # Decoding is one FFmpeg seek per checked frame; run them side by side.
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(min(8, os.cpu_count() or 1)) as threads:
        decoded = dict(zip(sorted(checks), threads.map(lambda n: decoded_frame(master, n, rate, (width, height)),
                                                       sorted(checks))))
    for n in sorted(checks):
        t = float(Fraction(n)/rate)
        image, k, _ = score.frame(min(t, score.duration), width, height)
        got = decoded[n]
        same = got == image.tobytes()
        expected_k = max(i for i, s in enumerate(score.starts[:-1]) if s <= t)
        ok &= same and k == expected_k
        rows.append({"frame": n, "time": round(t, 9), "chapter": k+1, "why": checks[n], "decoded_matches_render": same})
    with Image.open(still) as im:
        terminal_ok = im.convert("RGBA").tobytes() == score.frame(score.duration, width, height)[0].tobytes()
    ok &= terminal_ok
    from contract import check as progress_check, summary as progress_summary
    contract = progress_check(score, width, height, rate)
    (out/"progress-contract.txt").write_text(progress_summary(contract) + "\n", encoding="utf8", newline="\n")
    bar_ok = contract["passed"] or bool(getattr(a, "allow_non_bar", False))
    ok &= bar_ok
    command = ["python", "commission/bard.py", "render", shown(a.job), shown(a.scene), "-o", "NEW.mov",
               "--font", shown(score.font), "--face", str(score.face), "--size", f"{width}x{height}", "--fps", str(rate)]
    if score.emoji and a.emoji_font:
        command += ["--emoji-font", shown(score.emoji)]
    receipt = {
        "passed": bool(ok), "host": host_identity(), "scene": shown(a.scene), "scene_sha256": digest(a.scene),
        "scene_version": score.version, "project_sha256": manifest["project_sha256"], "source": src,
        "font": shown(score.font), "face": score.face, "font_sha256": score.font_hash,
        "emoji_font": shown(score.emoji) if score.emoji else None, "emoji_font_sha256": score.emoji_hash,
        "master": {"file": "master.mov", "codec": "qtrle", "pix_fmt": "argb", "width": width, "height": height,
                   "fps": str(rate), "frames": frames, "sha256": digest(master)},
        "terminal_still_matches": terminal_ok, "frame_checks": rows,
        "progress_contract": contract,
        "non_bar_allowed_by_operator": bool(getattr(a, "allow_non_bar", False)) and not contract["passed"],
        "replay": " ".join(f'"{x}"' if " " in x else x for x in command),
        "placement": "Separate track at time zero of the original cut, unscaled, original speed.",
        "not_checked": ["import into a specific editing application", "audio", "continuous viewing by a person"],
    }
    save(out/"receipt.json", receipt)
    lines = [f"# Delivery receipt · {'PASS' if ok else 'FAIL'}", "",
             f"- Scene: `{shown(a.scene)}` (v{score.version}, sha256 {receipt['scene_sha256'][:16]}…)",
             f"- Master: `master.mov`, QuickTime Animation ARGB, {width}×{height}, {rate} fps, {frames} frames",
             f"- Font: {score.font.name} face {score.face} (sha256 {score.font_hash[:16]}…)" +
             (f"; emoji {score.emoji.name}" if score.emoji else ""),
             f"- Decoded frames compared with independent renders: {sum(r['decoded_matches_render'] for r in rows)}/{len(rows)} identical"
             f" (every chapter start, the frame before and after, first, last, 3 seeded random seeks)",
             f"- Terminal still at {score.duration}s matches: {terminal_ok}",
             f"- Progress contract: {'PASS' if contract['passed'] else 'FAIL'}" +
             ("" if contract["passed"] else " (delivered anyway: --allow-non-bar)" if bar_ok else
              " (a delivery must be a chapter progress bar; see progress-contract.txt)"),
             f"- Review sheets: `review/`" + ("; silent proof: `proof.mp4`" if a.video else ""), "",
             "Replay without any model call:", "", "    " + receipt["replay"], ""]
    (out/"receipt.md").write_text("\n".join(lines), encoding="utf8", newline="\n")
    return ok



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

def main(argv=None):
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__)
    commands = ap.add_subparsers(dest="command",required=True)
    p = commands.add_parser("prepare", help="sample a local film and make a new commission folder")
    p.add_argument("video",type=Path)
    p.add_argument("project",type=Path)
    p.add_argument("-o","--output",type=Path,required=True)
    p.add_argument("--captions",type=Path)
    p.add_argument("--notes",type=Path)
    p.add_argument("--samples",type=int,default=24)
    for key,label in (("review","inspect a scene over the sampled footage"),
                      ("render","export an offline PNG, MOV or silent MP4"),
                      ("deliver","review, master, terminal still and frame-exact decode check with a receipt"),
                      ("desk","write an offline page to watch, compare and adjust takes over the film")):
        p=commands.add_parser(key,help=label)
        p.add_argument("job",type=Path)
        if key=="desk":
            p.add_argument("scenes",type=Path,nargs="+")
        else:
            p.add_argument("scene",type=Path)
        p.add_argument("-o","--output",type=Path,required=True)
        p.add_argument("--font",type=Path)
        p.add_argument("--face",type=int,default=0)
        p.add_argument("--emoji-font",type=Path,help="colour emoji face; version 2 scenes find one automatically")
        if key!="review":
            p.add_argument("--video",type=Path)
            p.add_argument("--size")
            p.add_argument("--fps")
        if key in ("render","desk"):
            p.add_argument("--at",type=float,default=0)
        if key=="render":
            p.add_argument("--length",type=float)
        if key=="deliver":
            p.add_argument("--allow-non-bar",action="store_true",
                           help="deliver even if the progress contract fails (recorded in the receipt)")
        if key=="desk":
            p.add_argument("--title")
            p.add_argument("--check-film",action="store_true",help="hash the film to confirm it is the prepared original")
    a = ap.parse_args(argv)
    status = True
    with stage(a.output, a.command not in ("render","desk")) as out:
        if a.command=="prepare":
            prepare(a,out)
        elif a.command=="desk":
            desk(a,out)
        else:
            manifest,score=get_job(a.job,a.scene,a.font,a.face,a.emoji_font)
            if a.command=="deliver":
                status = deliver(a,out,manifest,score)
            else:
                (render if a.command=="render" else review)(a,out,manifest,score)
    print(a.output)
    if not status:
        sys.exit("Progress Bard: delivery verification FAILED, see receipt.json")


if __name__=="__main__":
    try:
        main()
    except (ValueError,OSError,ArithmeticError,subprocess.SubprocessError,TypeError,KeyError,
            AttributeError,IndexError,RecursionError,Image.DecompressionBombError) as e:
        sys.exit("Progress Bard: "+str(e))
