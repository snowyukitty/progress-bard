#!/usr/bin/env python3
"""Drive a desk page the way a creator would, then hand the saved revision to the host.

Only the page's own controls are used: a slider, a choice button, a drag on the picture to
reserve a region, the note field and Save revision. No JSON or formula is touched.

    python tests/desk_flow.py DESK.html JOB -o REVISION.json [--take 1] [--shots DIR]
        [--set NAME=VALUE ...] [--region x,y,w,h] [--note TEXT]

Without --set, the first number control moves to its minimum and the first choice control
moves to its second option. Exit status is non-zero when the page reports an error or the
host rejects the saved file.
"""
import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"commission"))
from score import Score  # noqa: E402


async def drive(a):
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        browser = await p.chromium.launch(args=["--allow-file-access-from-files"])
        page = await browser.new_page(viewport={"width": 1500, "height": 980}, accept_downloads=True)
        await page.add_init_script("window.showSaveFilePicker = undefined;")
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        await page.goto(a.desk.resolve().as_uri())
        await page.wait_for_timeout(1500)
        await page.keyboard.press(str(a.take))
        await page.wait_for_timeout(300)
        shots = a.shots
        if shots:
            shots.mkdir(parents=True, exist_ok=True)
            await page.screenshot(path=str(shots/"1-before.png"))
        controls = await page.evaluate("() => __desk.takes[__desk.state.take].draft.controls || {}")
        wanted = dict(kv.split("=", 1) for kv in a.set)
        if not wanted:
            num = next((k for k, c in controls.items() if c["type"] == "number"), None)
            cho = next((k for k, c in controls.items() if c["type"] == "choice"), None)
            if num:
                wanted[num] = str(controls[num]["min"])
            if cho:
                wanted[cho] = controls[cho]["options"][1]
        rows = page.locator("#controls .ctl")
        names = list(controls)
        for name, value in wanted.items():
            c = controls[name]
            row = rows.nth(names.index(name))
            if c["type"] == "number":
                await row.locator("input[type=range]").evaluate(
                    "(el, v) => { el.value = v; el.dispatchEvent(new Event('input', {bubbles: true})); }", value)
            elif c["type"] == "choice":
                await row.get_by_role("button", name=value, exact=True).click()
            else:
                await row.locator("input[type=color]").evaluate(
                    "(el, v) => { el.value = v; el.dispatchEvent(new Event('input', {bubbles: true})); }", value.lower())
            rows = page.locator("#controls .ctl")  # the panel rebuilds after each change
        if a.region:
            x, y, w, h = map(float, a.region.split(","))
            await page.click("#draw")
            stage = page.locator("canvas.stage").first
            box = await stage.bounding_box()
            await page.mouse.move(box["x"] + x*box["width"], box["y"] + y*box["height"])
            await page.mouse.down()
            await page.mouse.move(box["x"] + (x+w)*box["width"], box["y"] + (y+h)*box["height"], steps=8)
            await page.mouse.up()
            await page.wait_for_timeout(200)
        await page.fill("#revnote", a.note)
        if shots:
            await page.screenshot(path=str(shots/"2-adjusted.png"))
        async with page.expect_download() as info:
            await page.click("#save")
        download = await info.value
        await download.save_as(str(a.output))
        await page.wait_for_timeout(300)
        if shots:
            await page.screenshot(path=str(shots/"3-saved.png"))
        command = await page.text_content("#cmd")
        await browser.close()
        return errors, command, wanted


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("desk", type=Path)
    ap.add_argument("job", type=Path)
    ap.add_argument("-o", "--output", type=Path, required=True)
    ap.add_argument("--take", type=int, default=1)
    ap.add_argument("--set", action="append", default=[])
    ap.add_argument("--region")
    ap.add_argument("--note", default="Quieter, different marks, keep the lower centre clear.")
    ap.add_argument("--shots", type=Path)
    ap.add_argument("--font", type=Path)
    a = ap.parse_args()
    if a.output.exists():
        sys.exit(f"choose a fresh output path, {a.output} already exists")
    errors, command, wanted = asyncio.run(drive(a))
    scene = json.loads(a.output.read_text(encoding="utf8"))
    project = json.loads((a.job/"project.json").read_text(encoding="utf8"))
    Score(project, scene, a.font)  # the host must accept what the page saved
    print(json.dumps({"saved": str(a.output), "changed": wanted, "reserve": scene.get("reserve"),
                      "revision": scene.get("revision"), "page_errors": errors, "next": command}, indent=1, ensure_ascii=False))
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
