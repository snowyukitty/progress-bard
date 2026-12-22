#!/usr/bin/env python3
"""Generate original pixel-art test films for Progress Bard commissions.

These films exist so that a per-film commission can be exercised on footage
no preset was written for. Every frame is drawn here from deterministic code:
no stock media, no third-party art. Each film ships with its chapter project.

    python scripts/fixture_films.py bakery  -o examples/films
    python scripts/fixture_films.py tidepool -o examples/films
    python scripts/fixture_films.py market  -o examples/films
"""
import argparse
import json
import math
import random
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

FPS = 24


def lerp(a, b, t):
    return a + (b - a) * t


def mixc(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return tuple(round(lerp(x, y, t)) for x, y in zip(c1, c2))


def hexc(s):
    return tuple(bytes.fromhex(s.lstrip("#")))


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def encode(frames, size, out, scale):
    """Pipe RGB frames into a constant-rate H.264 file, upscaled with nearest neighbour."""
    w, h = size
    cmd = ["ffmpeg", "-hide_banner", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{w}x{h}", "-framerate", str(FPS), "-i", "pipe:0",
           "-vf", f"scale={w*scale}:{h*scale}:flags=neighbor,format=yuv420p",
           "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-movflags", "+faststart", str(out)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for img in frames:
        p.stdin.write(img.tobytes())
    p.stdin.close()
    if p.wait():
        raise SystemExit("ffmpeg failed")


def cut_at(edl, t):
    shot = edl[0]
    for row in edl:
        if row[0] <= t:
            shot = row
    return shot


# ---------------------------------------------------------------- bakery ---

BAKERY_CHAPTERS = [
    (0.0, "Feeding the starter", "Starter", "🫙"),
    (4.5, "Mix and rest", "Mix", "🥣"),
    (9.0, "Stretch and fold", "Fold", "🤲"),
    (14.0, "Bulk rise", "Rise", "⏳"),
    (21.0, "Shaping the loaf", "Shape", "🫓"),
    (25.0, "Cold proof overnight", "Proof", "❄️"),
    (29.5, "Scoring the crust", "Score", "🔪"),
    (32.5, "Into the oven", "Bake", "🔥"),
    (37.5, "The crust sings", "Crackle", "👂"),
    (41.0, "Morning", "Morning", "🌅"),
]
BAKERY_DURATION = 46.0
BAKERY_EDL = [
    (0.0, "wide"), (2.2, "jar"), (4.5, "bowl"), (7.0, "wide"), (9.0, "fold"), (11.5, "clock"),
    (12.5, "fold"), (14.0, "clock"), (16.5, "rise"), (19.0, "wide"), (20.75, "board"),
    (25.0, "fridge"), (29.5, "score"), (32.5, "oven"), (35.0, "wide"), (37.5, "crackle"),
    (41.0, "morning"),
]


class Bakery:
    W, H = 320, 180

    def __init__(self):
        rnd = random.Random(7)
        self.stars = [(rnd.randrange(14, 92), rnd.randrange(14, 62), rnd.random()) for _ in range(26)]
        self.flour = [(rnd.randrange(0, 320), rnd.randrange(0, 180), rnd.random()) for _ in range(160)]
        self.bubbles = [(rnd.random(), rnd.random(), rnd.random()) for _ in range(40)]
        self.sparks = [(rnd.random(), rnd.random(), rnd.random()) for _ in range(70)]

    # global state shared by all shots: the night passes in the window and on the clock
    def night(self, t):
        return t / BAKERY_DURATION

    def sky(self, t):
        n = self.night(t)
        deep, late, dawn = hexc("#0d1230"), hexc("#1b2450"), hexc("#f2a774")
        if n < 0.82:
            return mixc(deep, late, n / 0.82)
        return mixc(late, dawn, smooth((n - 0.82) / 0.18))

    def lamp(self, t):
        # the kitchen lamp burns until the loaf is in the oven, then the oven is the only light
        return 1.0 - smooth((t - 33.5) / 1.5) if t < 41 else 0.0

    def oven(self, t):
        if t < 32.5:
            return 0.0
        if t < 41:
            return smooth((t - 32.5) / 2.0)
        return max(0.0, 1 - (t - 41) / 3)

    def clock(self, d, cx, cy, r, t, spin=0.0):
        hours = 22 + 9 * self.night(t) + spin  # 10 pm to 7 am
        d.ellipse((cx - r - 1, cy - r - 1, cx + r + 1, cy + r + 1), fill=hexc("#2a1d16"))
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=hexc("#efe2c4"))
        for j in range(12):
            a = j * math.tau / 12
            d.point((cx + (r - 2) * math.sin(a), cy - (r - 2) * math.cos(a)), fill=hexc("#5b4636"))
        ha = (hours % 12) / 12 * math.tau
        ma = (hours % 1) * math.tau
        d.line((cx, cy, cx + r * .5 * math.sin(ha), cy - r * .5 * math.cos(ha)), fill=hexc("#2a1d16"), width=max(1, r // 6))
        d.line((cx, cy, cx + r * .82 * math.sin(ma), cy - r * .82 * math.cos(ma)), fill=hexc("#7a2e20"), width=1)

    def window(self, d, x0, y0, x1, y1, t):
        sky = self.sky(t)
        d.rectangle((x0, y0, x1, y1), fill=sky)
        n = self.night(t)
        for sx, sy, b in self.stars:
            if x0 < sx < x1 and y0 < sy < y1:
                vis = (1 - smooth((n - .7) / .2)) * (0.5 + 0.5 * math.sin(t * 2 + b * 9))
                if vis > .3:
                    d.point((sx, sy), fill=mixc(sky, hexc("#fff6d8"), vis))
        # the moon crosses the window over the whole night
        mx = lerp(x0 + 8, x1 - 8, n)
        my = y0 + 10 + 18 * (2 * n - 1) ** 2
        if n < .92:
            d.ellipse((mx - 5, my - 5, mx + 5, my + 5), fill=mixc(hexc("#f6efd2"), sky, smooth((n - .8) / .12)))
        # rooftops
        roof = mixc(hexc("#070915"), hexc("#3a2a3a"), smooth((n - .82) / .18))
        pts = [(x0, y1), (x0, y1 - 10), (x0 + 12, y1 - 18), (x0 + 24, y1 - 10), (x0 + 30, y1 - 10),
               (x0 + 30, y1 - 22), (x0 + 42, y1 - 22), (x0 + 42, y1 - 12), (x0 + 58, y1 - 16),
               (x1 - 10, y1 - 14), (x1, y1 - 20), (x1, y1)]
        d.polygon(pts, fill=roof)
        # one neighbour window: its light goes out at 3 a.m. and back on at dawn
        lit = n < 0.45 or n > 0.9
        d.rectangle((x0 + 33, y1 - 18, x0 + 36, y1 - 15), fill=hexc("#ffd27a") if lit else roof)
        d.rectangle((x0 - 2, y0 - 2, x1 + 2, y1 + 2), outline=hexc("#3b2a20"), width=2)
        d.line(((x0 + x1) // 2, y0, (x0 + x1) // 2, y1), fill=hexc("#3b2a20"), width=2)
        d.line((x0, (y0 + y1) // 2, x1, (y0 + y1) // 2), fill=hexc("#3b2a20"), width=1)

    def room_light(self, t):
        return max(self.lamp(t), 0.75 * self.oven(t), 0.9 * smooth((t - 41) / 3))

    def wall(self, img, t):
        light = self.room_light(t)
        top, bottom = mixc(hexc("#140e10"), hexc("#5a3b2c"), light), mixc(hexc("#0b0809"), hexc("#3a261d"), light)
        d = ImageDraw.Draw(img)
        for y in range(self.H):
            d.line((0, y, self.W, y), fill=mixc(top, bottom, y / self.H))
        return d

    def dough(self, d, cx, cy, rx, ry, t, light, wobble=0.0, color="#efd9b0"):
        base = mixc(hexc("#3a2d22"), hexc(color), light)
        pts = []
        for j in range(28):
            a = j / 28 * math.tau
            k = 1 + wobble * math.sin(3 * a + t * 3)
            pts.append((cx + rx * k * math.cos(a), cy + ry * k * math.sin(a) * (0.75 if math.sin(a) < 0 else 1)))
        d.polygon(pts, fill=base)
        d.arc((cx - rx * .6, cy - ry * .7, cx + rx * .2, cy - ry * .1), 200, 290, fill=mixc(base, (255, 255, 255), .35))

    def rise(self, t):
        # dough volume: flat until bulk, grows to 1.6x, deflates at shaping, springs in the oven
        if t < 14:
            return 1.0
        if t < 21:
            return 1 + .6 * smooth((t - 14) / 6.5)
        return 1.6

    def shot_wide(self, t):
        img = Image.new("RGB", (self.W, self.H))
        d = self.wall(img, t)
        light = self.room_light(t)
        self.window(d, 26, 20, 116, 86, t)
        self.clock(d, 160, 40, 14, t)
        # shelves with jars
        d.rectangle((190, 58, 262, 60), fill=mixc(hexc("#1b120d"), hexc("#7a5238"), light))
        for j, c in enumerate(("#c9a26b", "#9d6a4a", "#d8c7a0", "#7d8a5a")):
            d.rectangle((196 + j * 17, 44, 205 + j * 17, 57), fill=mixc(hexc("#1a1412"), hexc(c), light))
        # oven
        glow = self.oven(t)
        d.rectangle((236, 92, 306, 150), fill=mixc(hexc("#151213"), hexc("#4b4546"), light))
        d.rectangle((246, 104, 296, 132), fill=mixc(hexc("#0c0a0a"), hexc("#ff8a2a"), glow))
        if glow > .1:
            for y in range(104, 133, 3):
                d.line((246, y, 296, y), fill=mixc(hexc("#ff8a2a"), hexc("#ffd27a"), .5 + .5 * math.sin(t * 5 + y)))
        # counter
        d.rectangle((0, 132, 236, 180), fill=mixc(hexc("#140d09"), hexc("#8a5d3b"), light))
        d.line((0, 132, 236, 132), fill=mixc(hexc("#1e140e"), hexc("#c08a5a"), light))
        # objects on the counter depend on the stage of the night
        if t < 21:
            d.rectangle((40, 112, 56, 132), fill=mixc(hexc("#1c2228"), hexc("#a8c4cc"), light))  # jar
            d.rectangle((40, 112 + 20 - 12 * min(1, t / 4), 56, 132), fill=mixc(hexc("#2a241c"), hexc("#e8dcc0"), light))
            d.ellipse((80, 108, 140, 134), fill=mixc(hexc("#1a1410"), hexc("#b0643c"), light))
            self.dough(d, 110, 114, 22 * math.sqrt(self.rise(t)), 6 * self.rise(t), t, light)
        elif t < 41:
            d.rectangle((70, 126, 150, 132), fill=mixc(hexc("#1a1410"), hexc("#a57a50"), light))
        else:
            pass
        # lamp
        lamp = self.lamp(t)
        d.line((160, 0, 160, 66), fill=hexc("#1a1210"))
        d.polygon([(150, 66), (170, 66), (166, 58), (154, 58)], fill=mixc(hexc("#221713"), hexc("#d8a35a"), lamp))
        if lamp > .05:
            cone = Image.new("L", (self.W, self.H))
            ImageDraw.Draw(cone).polygon([(152, 67), (168, 67), (215, 132), (105, 132)], fill=round(36 * lamp))
            img.paste(hexc("#ffe2a6"), (0, 0), cone)
        if t >= 41:
            self.morning_overlay(img, t)
        return img

    def shot_jar(self, t):
        img = Image.new("RGB", (self.W, self.H))
        d = self.wall(img, t)
        light = self.room_light(t)
        d.rectangle((0, 150, 320, 180), fill=mixc(hexc("#140d09"), hexc("#8a5d3b"), light))
        d.rectangle((120, 30, 200, 152), fill=mixc(hexc("#1c2228"), hexc("#9fbcc4"), light))
        level = 128 - 46 * smooth((t - 2.2) / 2.2)
        d.rectangle((124, level, 196, 148), fill=mixc(hexc("#2a241c"), hexc("#efe4c6"), light))
        for bx, by, bs in self.bubbles:
            y = level + 4 + (148 - level - 8) * ((by - t * (0.2 + bs * .3)) % 1)
            x = 128 + bx * 64
            r = 1 + round(bs * 2)
            d.ellipse((x - r, y - r, x + r, y + r), outline=mixc(hexc("#2a241c"), hexc("#c8b890"), light))
        # the rubber band that marks where the starter began
        d.rectangle((118, 120, 202, 123), fill=hexc("#c0392b"))
        d.rectangle((116, 22, 204, 32), fill=mixc(hexc("#1a1412"), hexc("#6b4a30"), light))
        return img

    def shot_bowl(self, t, fold=False):
        img = Image.new("RGB", (self.W, self.H))
        d = self.wall(img, t)
        light = self.room_light(t)
        d.rectangle((0, 0, 320, 180), fill=mixc(hexc("#140d09"), hexc("#7a5236"), light))
        for fx, fy, fb in self.flour:
            d.point((fx, fy), fill=mixc(hexc("#2a1e16"), hexc("#d9c7a8"), light * fb))
        d.ellipse((60, 18, 260, 170), fill=mixc(hexc("#1a1410"), hexc("#a85a34"), light))
        d.ellipse((72, 28, 248, 160), fill=mixc(hexc("#120d0a"), hexc("#6e3a22"), light))
        r = self.rise(t)
        wob = 0.0
        cx, cy = 160, 96
        if fold:
            ph = (t * .8) % 1
            wob = .18 * math.sin(ph * math.pi)
            cx += 20 * math.sin(ph * math.tau)
        else:
            wob = .06 if t < 7 else 0.02
        self.dough(d, cx, cy, 48 * math.sqrt(r), 36 * math.sqrt(r), t, light, wob)
        if fold:
            # hands come in from the bottom edge
            ph = (t * .8) % 1
            hy = 180 - 70 * math.sin(ph * math.pi)
            hand = mixc(hexc("#2a1c16"), hexc("#d79f7c"), light)
            d.rounded_rectangle((cx - 40, hy, cx - 8, hy + 60), 10, fill=hand)
            d.rounded_rectangle((cx + 8, hy + 6, cx + 40, hy + 66), 10, fill=hand)
        return img

    def shot_clock(self, t):
        img = Image.new("RGB", (self.W, self.H))
        self.wall(img, t)
        d = ImageDraw.Draw(img)
        spin = 0.0
        if 14 <= t < 16.5:
            spin = 3.5 * smooth((t - 14) / 2.5) - 3.5  # time-lapse catches up to the real night
        self.clock(d, 160, 90, 70, t, spin)
        return img

    def shot_board(self, t, score=False):
        img = Image.new("RGB", (self.W, self.H))
        d = ImageDraw.Draw(img)
        light = self.room_light(t)
        d.rectangle((0, 0, 320, 180), fill=mixc(hexc("#140d09"), hexc("#c09a6a"), light))
        for j in range(0, 180, 9):
            d.line((0, j, 320, j + 4), fill=mixc(hexc("#140d09"), hexc("#a8845a"), light))
        for fx, fy, fb in self.flour:
            d.point((fx, fy), fill=mixc(hexc("#2a1e16"), hexc("#f3ead8"), light))
        tight = smooth((t - 21) / 3.5) if not score else 1
        rx, ry = lerp(70, 54, tight), lerp(40, 48, tight)
        self.dough(d, 160, 92, rx, ry, t, light, 0.04 * (1 - tight), color="#f2e2c0")
        if score:
            # one confident cut, then the ear begins to open
            k = smooth((t - 30.2) / 0.6)
            x0, y0, x1, y1 = 126, 70, 196, 112
            d.line((x0, y0, lerp(x0, x1, k), lerp(y0, y1, k)), fill=mixc(hexc("#2a1e16"), hexc("#a0703c"), light), width=3)
            if t > 31:
                blade = (lerp(x0, x1, k) + 8, lerp(y0, y1, k) - 14)
            else:
                blade = (lerp(x0, x1, k) + 8, lerp(y0, y1, k) - 14)
            d.polygon([blade, (blade[0] + 26, blade[1] - 20), (blade[0] + 30, blade[1] - 15), (blade[0] + 4, blade[1] + 5)],
                      fill=mixc(hexc("#2a2a2e"), hexc("#d8dde2"), light))
        return img

    def shot_fridge(self, t):
        img = Image.new("RGB", (self.W, self.H))
        d = ImageDraw.Draw(img)
        close = smooth((t - 25.6) / 1.2)
        inside = hexc("#c9e3f2")
        d.rectangle((0, 0, 320, 180), fill=hexc("#05070b"))
        open_w = round(lerp(200, 0, close))
        if open_w > 0:
            d.rectangle((60, 20, 60 + open_w, 160), fill=inside)
            for y in (60, 110):
                d.line((60, y, 60 + open_w, y), fill=hexc("#8fb5c8"), width=2)
            d.ellipse((100, 70, 170, 108), fill=hexc("#b0794c"))
            d.ellipse((108, 74, 162, 102), fill=hexc("#f0dfbd"))
        # after the door closes: four seconds of near darkness, only a standby light
        if close > .99:
            blink = 1 if (t * 1.2) % 1 < .5 else 0
            d.rectangle((292, 150, 294, 152), fill=hexc("#3fd07a") if blink else hexc("#123a22"))
        return img

    def shot_oven(self, t, crackle=False):
        img = Image.new("RGB", (self.W, self.H))
        d = ImageDraw.Draw(img)
        glow = self.oven(t)
        d.rectangle((0, 0, 320, 180), fill=mixc(hexc("#0c0909"), hexc("#3a2a24"), glow))
        d.rounded_rectangle((30, 20, 290, 164), 10, fill=mixc(hexc("#0c0a0a"), hexc("#ff7a1e"), glow))
        for y in range(28, 160, 4):
            d.line((38, y, 282, y), fill=mixc(mixc(hexc("#0c0a0a"), hexc("#ff7a1e"), glow), hexc("#ffcf6a"), .35 * glow * (.5 + .5 * math.sin(y * .7 + t * 6))))
        d.rectangle((38, 128, 282, 132), fill=hexc("#2a1a12"))
        spring = smooth((t - 33) / 3.5)
        crust = smooth((t - 34) / 6)
        loaf = mixc(hexc("#efd9b0"), hexc("#8a4a1e"), crust)
        cy = 120 - 12 * spring
        d.ellipse((96, cy - 26 - 10 * spring, 224, 128), fill=loaf)
        d.arc((120, cy - 30 - 10 * spring, 200, cy + 2), 200, 330, fill=mixc(loaf, hexc("#f7e4b8"), .6), width=3)
        if crackle:
            for sx, sy, ss in self.sparks:
                life = (t * (0.7 + ss) + sx) % 1
                if life < .25:
                    x = 100 + sx * 120
                    y = cy - 30 + sy * 40 - life * 30
                    d.point((x, y), fill=hexc("#fff3c2"))
        return img

    def morning_overlay(self, img, t):
        k = smooth((t - 41) / 4)
        tint = Image.new("RGB", img.size, hexc("#f6b27c"))
        img.paste(Image.blend(img, tint, .18 * k))

    def shot_morning(self, t):
        img = Image.new("RGB", (self.W, self.H))
        d = ImageDraw.Draw(img)
        self.window(d, 40, 12, 280, 150, t)
        d.rectangle((0, 150, 320, 180), fill=hexc("#2a1a14"))
        # cooling rack and loaf in silhouette against the window
        d.line((90, 140, 230, 140), fill=hexc("#1a100c"), width=2)
        for x in range(96, 228, 8):
            d.line((x, 140, x, 146), fill=hexc("#1a100c"))
        d.ellipse((110, 104, 210, 142), fill=hexc("#5a2e14"))
        d.arc((124, 106, 196, 132), 200, 330, fill=hexc("#c48a4a"), width=2)
        self.morning_overlay(img, t)
        return img

    def frame(self, t):
        _, shot = cut_at(BAKERY_EDL, t)
        return {
            "wide": self.shot_wide, "jar": self.shot_jar, "bowl": self.shot_bowl,
            "fold": lambda t: self.shot_bowl(t, True), "clock": self.shot_clock,
            "rise": self.shot_bowl, "board": self.shot_board,
            "score": lambda t: self.shot_board(t, True), "fridge": self.shot_fridge,
            "oven": self.shot_oven, "crackle": lambda t: self.shot_oven(t, True),
            "morning": self.shot_morning,
        }[shot](t)


def project(chapters, duration, language, ids, extra=None):
    rows = []
    for j, (start, title, short, emoji, *more) in enumerate(chapters):
        row = {"id": f"{ids}-{j+1:02d}", "start": start, "title": title, "short": short, "emoji": emoji}
        if more:
            row.update(more[0])
        rows.append(row)
    out = {"version": 2, "language": language, "compact": "auto", "reducedMotion": False,
           "duration": duration, "chapters": rows}
    out.update(extra or {})
    return out


def make_bakery(out):
    film = Bakery()
    n = round(BAKERY_DURATION * FPS)
    encode((film.frame(i / FPS) for i in range(n)), (Bakery.W, Bakery.H), out / "overnight-proof.mp4", 2)
    return project(BAKERY_CHAPTERS, BAKERY_DURATION, "en", "loaf")


# -------------------------------------------------------------- tidepool ---

TIDE_CHAPTERS = [
    (0.0, "Question: where do anemones hide at low tide?", "Question", "❓"),
    (2.6, "Transect A, 0 to 10 m", "Transect A", "📏"),
    (5.0, "Quadrat 1: 14 anemones", "Q1 · 14", "🔢"),
    (7.2, "Quadrat 2: 3 anemones", "Q2 · 3", "🔢"),
    (9.0, "Quadrat 3: no anemones", "Q3 · 0", "🔢"),
    (10.6, "Hypothesis: they avoid the sun", "Sun?", "☀️"),
    (13.0, "Shade test", "Shade", "⛱️"),
    (15.8, "Not the sun", "Not sun", "🚫"),
    (17.4, "Water temperature, 19 °C against 24 °C", "19 vs 24 °C", "🌡️"),
    (20.0, "Wave exposure", "Waves", "🌊"),
    (22.6, "Crab count: 6", "Crabs · 6", "🦀"),
    (24.6, "Finding: shelter from waves, not shade", "Finding", "✅"),
    (28.0, "The tide returns", "Tide in", "🌊"),
]
TIDE_DURATION = 32.0
TIDE_EDL = [
    (0.0, "pool"), (1.3, "gauge"), (2.6, "tape"), (3.9, "pool"), (5.0, "quad", 1), (6.3, "tally"),
    (7.2, "quad", 2), (8.3, "tally"), (9.0, "quad", 3), (9.9, "tally"), (10.6, "sun"), (11.8, "gauge"),
    (13.0, "shade"), (14.6, "quad", 3), (15.8, "shade"), (16.6, "tally"), (17.4, "thermo", 19), (18.6, "thermo", 24),
    (19.3, "gauge"), (20.0, "waves"), (21.3, "quad", 1), (22.6, "crab"), (23.5, "tally"), (24.6, "pool"),
    (25.8, "waves"), (26.9, "tally"), (28.0, "gauge"), (29.4, "pool"),
]


class Tidepool:
    W, H = 180, 320

    def __init__(self):
        rnd = random.Random(11)
        self.rocks = [(rnd.randrange(0, 180), rnd.randrange(0, 320), rnd.randrange(10, 34)) for _ in range(14)]
        self.anemones = [(rnd.randrange(10, 170), rnd.randrange(20, 300), rnd.random()) for _ in range(26)]
        self.sand = [(rnd.randrange(0, 180), rnd.randrange(0, 320)) for _ in range(500)]
        self.foam = [rnd.random() for _ in range(60)]

    def level(self, t):
        # the tide falls for most of the film, bottoms out near 24 s, then returns
        if t < 24:
            return 1 - 0.8 * smooth(t / 24)
        return 0.2 + 0.8 * smooth((t - 24) / 8)

    def sunlight(self, t):
        return 1.0 if not (13 <= t < 17.4) else 0.55

    def water(self, d, t, top=0):
        for y in range(top, self.H, 3):
            k = 0.5 + 0.5 * math.sin(y * 0.15 + t * 2.4)
            d.line((0, y, self.W, y), fill=mixc(hexc("#1d5e6e"), hexc("#2f8a8f"), k * .6))

    def anemone(self, d, x, y, r, t, open_=1.0):
        d.ellipse((x - r, y - r, x + r, y + r), fill=hexc("#7a2a4a"))
        for j in range(10):
            a = j / 10 * math.tau + .3 * math.sin(t * 2 + j)
            rr = r + 2 + 3 * open_
            d.line((x, y, x + rr * math.cos(a), y + rr * math.sin(a)), fill=hexc("#e9789c"), width=1)
        d.ellipse((x - 2, y - 2, x + 2, y + 2), fill=hexc("#f6c2d2"))

    def shot_pool(self, t):
        img = Image.new("RGB", (self.W, self.H), hexc("#c9b48a"))
        d = ImageDraw.Draw(img)
        for x, y in self.sand:
            d.point((x, y), fill=hexc("#a8946c"))
        lvl = self.level(t)
        top = round(320 * (1 - lvl))
        self.water(d, t, top)
        for x, y, r in self.rocks:
            d.ellipse((x - r, y - r * .7, x + r, y + r * .7), fill=hexc("#4a4a4f"))
            d.arc((x - r, y - r * .7, x + r, y + r * .7), 200, 320, fill=hexc("#77777e"))
        for x, y, k in self.anemones:
            near_rock = any(math.hypot(x - rx, y - ry) < rr + 6 for rx, ry, rr in self.rocks)
            if near_rock:
                self.anemone(d, x, y, 3 + round(k * 2), t, 1 if y > top else .2)
        return img

    def shot_gauge(self, t):
        img = Image.new("RGB", (self.W, self.H), hexc("#9fc4d6"))
        d = ImageDraw.Draw(img)
        lvl = self.level(t)
        water = round(300 - 240 * lvl)
        d.rectangle((0, water, 180, 320), fill=hexc("#2a7480"))
        for j, f in enumerate(self.foam):
            x = (f * 180 + t * 9 * (1 + j % 3)) % 180
            d.point((x, water + (j % 4)), fill=hexc("#e8f4f4"))
        d.rectangle((80, 20, 100, 320), fill=hexc("#efe6cf"))
        for j in range(0, 11):
            y = 300 - 24 * j
            d.line((80, y, 92 if j % 5 else 100, y), fill=hexc("#b23a2a"), width=2)
        # the barnacle line: a dark band marks where the tide stood at the start
        d.rectangle((80, 56, 100, 62), fill=hexc("#5a5040"))
        return img

    def shot_tape(self, t):
        img = self.shot_pool(t)
        d = ImageDraw.Draw(img)
        k = smooth((t - 2.6) / 1.2)
        d.line((10, 300, 10 + 160 * k, 300 - 260 * k), fill=hexc("#f2d03b"), width=3)
        for j in range(0, 11):
            if j / 10 <= k:
                x, y = 10 + 16 * j, 300 - 26 * j
                d.line((x - 3, y - 3, x + 3, y + 3), fill=hexc("#1a1a1a"))
        return img

    def shot_quad(self, t, which):
        img = Image.new("RGB", (self.W, self.H), hexc("#c9b48a"))
        d = ImageDraw.Draw(img)
        rnd = random.Random(which)
        for _ in range(300):
            d.point((rnd.randrange(180), rnd.randrange(320)), fill=hexc("#a8946c"))
        n = {1: 14, 2: 3, 3: 0}[which]
        for _ in range(4 if which == 1 else 2):
            x, y = rnd.randrange(30, 150), rnd.randrange(80, 240)
            d.ellipse((x - 20, y - 14, x + 20, y + 14), fill=hexc("#4a4a4f"))
        sun = self.sunlight(t)
        for j in range(n):
            self.anemone(d, rnd.randrange(30, 150), rnd.randrange(70, 250), 4, t, sun)
        d.rectangle((20, 60, 160, 260), outline=hexc("#f7f2e2"), width=3)
        d.line((90, 60, 90, 260), fill=hexc("#f7f2e2"))
        d.line((20, 160, 160, 160), fill=hexc("#f7f2e2"))
        return img

    def shot_tally(self, t):
        img = Image.new("RGB", (self.W, self.H), hexc("#5b4b3a"))
        d = ImageDraw.Draw(img)
        d.rectangle((20, 30, 160, 300), fill=hexc("#f3eedf"))
        d.rectangle((70, 22, 110, 36), fill=hexc("#8a8a90"))
        for y in range(70, 300, 22):
            d.line((28, y, 152, y), fill=hexc("#b8c8d8"))
        # tally marks accumulate across the whole film: one more line for every sample counted
        marks = [14, 3, 0, 0, 0, 0, 0, 0, 0, 6]
        rows = [(1, 14), (2, 3), (3, 0)] + ([(4, 6)] if t >= 23.5 else [])
        for r, n in rows:
            y = 50 + r * 22
            for j in range(n):
                x = 36 + j * 7 + (j // 5) * 6
                if j % 5 == 4:
                    d.line((x - 28, y + 4, x + 1, y - 10), fill=hexc("#22304a"), width=2)
                else:
                    d.line((x, y - 10, x, y + 4), fill=hexc("#22304a"), width=2)
            if n == 0:
                d.ellipse((36, y - 10, 48, y + 4), outline=hexc("#22304a"), width=2)
        if t >= 24.6:
            d.rectangle((36, 200, 140, 214), outline=hexc("#b23a2a"), width=2)
        return img

    def shot_sun(self, t):
        img = self.shot_pool(t)
        glare = Image.new("RGB", img.size, hexc("#fff4c4"))
        img = Image.blend(img, glare, .35 + .1 * math.sin(t * 3))
        d = ImageDraw.Draw(img)
        d.ellipse((120, 16, 164, 60), fill=hexc("#fff8d8"))
        return img

    def shot_shade(self, t):
        img = self.shot_quad(t, 1)
        shade = Image.new("L", img.size, 0)
        ImageDraw.Draw(shade).ellipse((-40, 40, 200, 280), fill=110)
        img.paste(hexc("#1c2430"), (0, 0), shade)
        return img

    def shot_thermo(self, t, temp):
        img = Image.new("RGB", (self.W, self.H), hexc("#2a7480") if temp == 19 else hexc("#c9b48a"))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((78, 30, 102, 270), 12, fill=hexc("#f0f0f0"))
        d.ellipse((70, 254, 110, 294), fill=hexc("#d33a2a"))
        top = 250 - (temp - 10) * 9
        d.rectangle((86, top, 94, 262), fill=hexc("#d33a2a"))
        for j in range(10, 31, 5):
            y = 250 - (j - 10) * 9
            d.line((102, y, 112, y), fill=hexc("#f0f0f0"), width=2)
        return img

    def shot_waves(self, t):
        img = Image.new("RGB", (self.W, self.H), hexc("#2a7480"))
        d = ImageDraw.Draw(img)
        for j in range(6):
            y = (t * 60 + j * 60) % 380 - 40
            d.arc((-60, y, 240, y + 80), 200, 340, fill=hexc("#e8f4f4"), width=3)
        for x, y, r in self.rocks[:5]:
            d.ellipse((x - r, y - r * .7, x + r, y + r * .7), fill=hexc("#3a3a3f"))
        return img

    def shot_crab(self, t):
        img = self.shot_pool(t)
        d = ImageDraw.Draw(img)
        for j in range(6):
            x = 30 + j * 24 + 6 * math.sin(t * 5 + j)
            y = 200 + 20 * math.sin(j * 1.7) + (t - 22.6) * 18
            d.ellipse((x - 6, y - 4, x + 6, y + 4), fill=hexc("#d2552e"))
            d.line((x - 8, y - 6, x - 4, y - 2), fill=hexc("#d2552e"))
            d.line((x + 8, y - 6, x + 4, y - 2), fill=hexc("#d2552e"))
        return img

    def frame(self, t):
        row = cut_at(TIDE_EDL, t)
        shot, arg = row[1], (row[2] if len(row) > 2 else None)
        f = {"pool": self.shot_pool, "gauge": self.shot_gauge, "tape": self.shot_tape, "tally": self.shot_tally,
             "sun": self.shot_sun, "shade": self.shot_shade, "waves": self.shot_waves, "crab": self.shot_crab}
        if shot == "quad":
            return self.shot_quad(t, arg)
        if shot == "thermo":
            return self.shot_thermo(t, arg)
        return f[shot](t)


def make_tidepool(out):
    film = Tidepool()
    n = round(TIDE_DURATION * FPS)
    encode((film.frame(i / FPS) for i in range(n)), (Tidepool.W, Tidepool.H), out / "low-tide-survey.mp4", 2)
    return project(TIDE_CHAPTERS, TIDE_DURATION, "en", "tide")


# ---------------------------------------------------------------- market ---

MARKET = [
    # (title, short, emoji, han, kanji, awning colour)
    ("Night market opens · 夜市開張", "Open", "🏮", "開市", "開店", "#c0392b"),
    ("Oyster omelette 蚵仔煎", "Oyster", "🦪", "蚵仔煎", "牡蠣焼き", "#e67e22"),
    ("Bubble tea 珍珠奶茶", "Boba", "🧋", "珍奶", "タピオカ", "#8e5a3c"),
    ("Takoyaki たこ焼き", "Takoyaki", "🐙", "章魚燒", "たこ焼き", "#d35400"),
    ("Pepper buns 胡椒餅", "Pepper bun", "🥟", "胡椒餅", "胡椒餅", "#7f4f24"),
    ("Grilled squid", "Squid", "🦑", "烤魷魚", "イカ焼き", "#2c3e50"),
    ("Stinky tofu 臭豆腐", "Tofu", "🧈", "臭豆腐", "臭豆腐", "#556b2f"),
    ("Ring toss game", "Ring toss", "🎯", "套圈圈", "輪投げ", "#8e44ad"),
    ("Candied strawberries", "Tanghulu", "🍓", "糖葫蘆", "いちご飴", "#c2185b"),
    ("Yakitori 焼き鳥", "Yakitori", "🍢", "烤雞串", "焼き鳥", "#a04000"),
    ("Rain starts", "Rain", "🌧️", "下雨", "雨", "#34495e"),
    ("Under the awnings", "Shelter", "⛱️", "避雨", "雨宿り", "#5d6d7e"),
    ("Hot soy milk 豆漿", "Soy milk", "🥛", "豆漿", "豆乳", "#f5f5dc"),
    ("Scallion pancake 蔥油餅", "Pancake", "🥞", "蔥油餅", "ねぎ餅", "#b7950b"),
    ("Rain stops", "Clear", "🌤️", "雨停", "雨上がり", "#2e86c1"),
    ("Taiyaki たい焼き", "Taiyaki", "🐟", "鯛魚燒", "たい焼き", "#ca6f1e"),
    ("Shaved ice 剉冰", "Shaved ice", "🍧", "剉冰", "かき氷", "#48c9b0"),
    ("Fortune teller", "Fortune", "🔮", "算命", "占い", "#4a235a"),
    ("Second tea stall", "Tea again", "🍵", "茶攤", "茶屋", "#1e8449"),
    ("Grilled corn 焼きとうもろこし", "Corn", "🌽", "烤玉米", "焼きもろこし", "#d4ac0d"),
    ("Goldfish scooping 金魚すくい", "Goldfish", "🐠", "撈金魚", "金魚すくい", "#2471a3"),
    ("Lost child announcement", "Lost child", "📢", "廣播", "迷子", "#922b21"),
    ("Found", "Found", "🤝", "找到了", "見つかった", "#117864"),
    ("Mochi 麻糬", "Mochi", "🍡", "麻糬", "もち", "#f1948a"),
    ("Beef noodle soup 牛肉麵", "Beef noodle", "🍜", "牛肉麵", "牛肉麺", "#784212"),
    ("Karaoke corner", "Karaoke", "🎤", "卡拉OK", "カラオケ", "#6c3483"),
    ("Fireworks, far away", "Fireworks", "🎆", "煙火", "花火", "#1b2631"),
    ("Taro balls 芋圓", "Taro balls", "🟣", "芋圓", "タロ団子", "#7d3c98"),
    ("Okonomiyaki お好み焼き", "Okonomi", "🥘", "大阪燒", "お好み焼き", "#a93226"),
    ("Sugarcane juice 甘蔗汁", "Sugarcane", "🥤", "甘蔗汁", "サトウキビ", "#28b463"),
    ("Closing the first stalls", "Closing", "🔚", "收攤", "店じまい", "#566573"),
    ("Last bubble tea", "Boba again", "🧋", "最後一杯", "最後の一杯", "#8e5a3c"),
    ("Lanterns switched off", "Lights off", "🌑", "熄燈", "消灯", "#212f3d"),
    ("Sweeping up", "Sweep", "🧹", "打掃", "掃除", "#616a6b"),
    ("Cats come out 貓", "Cats", "🐈", "貓", "猫", "#4d5656"),
    ("A delivery scooter", "Scooter", "🛵", "機車", "スクーター", "#1f618d"),
    ("Empty street", "Empty", "🛣️", "空街", "空っぽの通り", "#283747"),
    ("Convenience store glow", "Store", "🏪", "超商", "コンビニ", "#239b56"),
    ("Last train home 末班車", "Last train", "🚃", "末班車", "終電", "#2e4053"),
    ("Goodnight · 晚安", "Goodnight", "🌙", "晚安", "おやすみ", "#17202a"),
]
MARKET_DURATION = 180.0


def market_starts():
    rnd = random.Random(40)
    raw = [rnd.uniform(1.2, 8.0) for _ in MARKET]
    raw[10], raw[14], raw[21], raw[22] = 1.4, 1.3, 2.2, 1.2  # the rain and the lost child are brief
    scale = MARKET_DURATION / sum(raw)
    starts, t = [], 0.0
    for r in raw:
        starts.append(round(t, 3))
        t += r * scale
    return starts


class Market:
    W, H = 320, 180

    def __init__(self):
        self.starts = market_starts()
        rnd = random.Random(5)
        self.people = [(rnd.random(), rnd.uniform(.6, 1.4), rnd.choice(["#2b2d42", "#3d405b", "#463f3a", "#22223b"]))
                       for _ in range(28)]
        self.drops = [(rnd.random(), rnd.random()) for _ in range(120)]

    def chapter(self, t):
        k = 0
        for j, s in enumerate(self.starts):
            if s <= t:
                k = j
        return k

    def crowd(self, t):
        k = self.chapter(t)
        return 1.0 if k < 30 else max(0.0, 1 - (k - 30) / 4)

    def lights(self, t):
        return 1.0 if self.chapter(t) < 32 else 0.0

    def rain(self, t):
        k = self.chapter(t)
        return 10 <= k < 14

    def stall(self, d, x, j, t):
        title, short, emoji, han, kanji, awning = MARKET[j]
        lit = self.lights(t)
        c = hexc(awning)
        d.rectangle((x, 70, x + 96, 140), fill=mixc(hexc("#161616"), hexc("#3a2f2a"), .5 + .5 * lit))
        for s in range(0, 96, 12):
            d.polygon([(x + s, 62), (x + s + 12, 62), (x + s + 12, 78), (x + s, 78)],
                      fill=mixc(c, hexc("#f4f1ea"), .65 if (s // 12) % 2 else 0) if lit else mixc(c, hexc("#000000"), .6))
        # sign: blocks, not lettering
        d.rectangle((x + 20, 84, x + 76, 96), fill=mixc(hexc("#111111"), hexc("#f7dc6f"), lit))
        for b in range(5):
            d.rectangle((x + 24 + b * 10, 87, x + 30 + b * 10, 93), fill=mixc(hexc("#111111"), c, lit))
        d.rectangle((x + 8, 110, x + 88, 118), fill=mixc(hexc("#1a1a1a"), hexc("#8d6e63"), .4 + .6 * lit))
        if lit:
            for s in range(3):
                y = 104 - ((t * 20 + s * 9 + j * 5) % 26)
                d.point((x + 30 + s * 16 + 3 * math.sin(t * 2 + s), y), fill=hexc("#f2f3f4"))

    def street(self, t):
        img = Image.new("RGB", (self.W, self.H))
        d = ImageDraw.Draw(img)
        k = self.chapter(t)
        night = mixc(hexc("#0b1026"), hexc("#05060c"), k / 40)
        d.rectangle((0, 0, 320, 180), fill=night)
        d.rectangle((0, 140, 320, 180), fill=hexc("#22252b") if not self.rain(t) else hexc("#2b3440"))
        # the walk: the camera drifts past stalls; the stall of the current chapter is centred
        local = (t - self.starts[k]) / max(.5, (self.starts[k + 1] if k + 1 < len(self.starts) else MARKET_DURATION) - self.starts[k])
        offset = -96 * local + 112
        for dj in (-2, -1, 0, 1, 2):
            j = k + dj
            if 0 <= j < len(MARKET):
                self.stall(d, offset + dj * 104, j, t)
        lit = self.lights(t)
        # string lights: a sag of bulbs that goes dark near the end
        for x in range(-10, 330, 14):
            y = 40 + 8 * math.sin((x + offset) / 50)
            on = lit * (0.7 + 0.3 * math.sin(t * 3 + x))
            d.ellipse((x - 2, y - 2, x + 2, y + 2), fill=mixc(hexc("#2a2a2a"), hexc("#ffd166"), on))
        crowd = self.crowd(t)
        for j, (p, sp, col) in enumerate(self.people):
            if j / len(self.people) > crowd:
                continue
            x = (p * 400 + t * 18 * sp) % 400 - 40
            d.rounded_rectangle((x, 118, x + 10, 160), 4, fill=hexc(col))
            d.ellipse((x + 1, 108, x + 9, 117), fill=hexc(col))
        if self.rain(t):
            for rx, ry in self.drops:
                x, y = rx * 320, (ry * 180 + t * 220) % 180
                d.line((x, y, x - 2, y + 6), fill=hexc("#8fb3d9"))
        if k == 26:  # fireworks, far away
            for f in range(3):
                ph = (t * .7 + f / 3) % 1
                cx, cy, r = 60 + f * 90, 30 + 8 * f, 4 + 20 * ph
                for a in range(12):
                    ang = a / 12 * math.tau
                    d.point((cx + r * math.cos(ang), cy + r * math.sin(ang)), fill=mixc(hexc("#ff6b6b"), night, ph))
        if k >= 34:  # the cats keep the street once people have gone
            for c in range(2):
                x = 140 + c * 40 + 4 * math.sin(t + c)
                d.polygon([(x, 150), (x + 12, 150), (x + 10, 140), (x + 2, 140)], fill=hexc("#c0a080"))
                d.polygon([(x + 1, 140), (x + 3, 136), (x + 5, 140)], fill=hexc("#c0a080"))
        return img

    def closeup(self, t, j):
        img = Image.new("RGB", (self.W, self.H), hexc("#1b1b1b"))
        d = ImageDraw.Draw(img)
        c = hexc(MARKET[j][5])
        d.ellipse((90, 30, 230, 170), fill=hexc("#f0ece2"))
        d.ellipse((110, 50, 210, 150), fill=c)
        rnd = random.Random(j)
        for _ in range(30):
            x, y = rnd.randrange(120, 200), rnd.randrange(60, 140)
            d.point((x, y), fill=mixc(c, hexc("#ffffff"), .5))
        for s in range(4):
            y = 40 - ((t * 25 + s * 11) % 40)
            d.line((140 + s * 12, y + 20, 142 + s * 12, y + 8), fill=hexc("#dcdcdc"))
        return img

    def frame(self, t):
        k = self.chapter(t)
        a = self.starts[k]
        b = self.starts[k + 1] if k + 1 < len(self.starts) else MARKET_DURATION
        # food chapters cut to a close-up for the middle third; others stay on the street
        food = MARKET[k][2] in "🦪🧋🐙🥟🦑🧈🍓🍢🥛🥞🐟🍧🌽🍡🍜🟣🥘🥤"
        if food and b - a > 3 and a + (b - a) / 3 <= t < a + 2 * (b - a) / 3:
            return self.closeup(t, k)
        return self.street(t)


def make_market(out):
    film = Market()
    n = round(MARKET_DURATION * FPS)
    encode((film.frame(i / FPS) for i in range(n)), (Market.W, Market.H), out / "night-market.mp4", 2)
    rows = []
    for j, ((title, short, emoji, han, kanji, _), start) in enumerate(zip(MARKET, film.starts)):
        rows.append((start, title, short, emoji, {"han": han, "kanji": kanji}))
    return project(rows, MARKET_DURATION, "mixed", "mkt")


FILMS = {"bakery": make_bakery, "tidepool": make_tidepool, "market": make_market}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("film", choices=sorted(FILMS))
    ap.add_argument("-o", "--out", type=Path, default=Path("examples/films"))
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    proj = FILMS[a.film](a.out)
    name = {"bakery": "overnight-proof", "tidepool": "low-tide-survey", "market": "night-market"}[a.film]
    (a.out / f"{name}.json").write_text(json.dumps(proj, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(a.out / f"{name}.mp4")


if __name__ == "__main__":
    main()
