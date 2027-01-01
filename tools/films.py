"""Pictures and films of the README, all calculated from plans/shop.yaml.

python tools/films.py story | search | lines | faces | privacy | banner | mp4 OUT_DIR [walk search alarms]
Frames are kept in build/, so that banner and mp4 do not calculate them again.
"""
from __future__ import annotations

import hashlib
import math
import pickle
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools/style")]
import okna as o  # noqa: E402
from okna import Box  # noqa: E402
from ostre import Ostry, zapisz  # noqa: E402

from cctvplan.analytics import Line, Motion, Zone  # noqa: E402
from cctvplan.camera import CLASSES, class_of  # noqa: E402
from cctvplan.masks import masks, paint  # noqa: E402
from cctvplan.plan import Plan  # noqa: E402
from cctvplan.render import LIGHT, camera_picture, capybara, frame_of, haze, night, overview, person, project  # noqa: E402
from cctvplan.search import Table, improve, places  # noqa: E402
from cctvplan.vision import density, looks_inside, summary  # noqa: E402

ASSETS, BUILD = ROOT / "docs/assets", ROOT / "build"
FONT = str(ROOT / "tools/style/fonts/LiberationSans-Bold.ttf")
NAMES = [c[0] for c in CLASSES]
WORDS = {None: "NOT SEEN", "monitor": "a dot", "detect": "SOMEBODY", "observe": "SEEN", "recognise": "RECOGNISED", "identify": "IDENTIFIED"}
RED = (226, 44, 60)
W, H = 1080, 608


def colour(name):
    if name is None:
        return RED
    return tuple(int(255 * min(1, v ** .6)) for v in LIGHT[NAMES.index(name)])


def font(size):
    return ImageFont.truetype(FONT, size)


def along(walk, s):
    for (x0, y0), (x1, y1) in zip(walk, walk[1:], strict=False):
        n = math.dist((x0, y0), (x1, y1))
        if s <= n:
            return x0 + (x1 - x0) * s / n, y0 + (y1 - y0) * s / n
        s -= n
    return tuple(walk[-1])


def step(walk, s):
    """Place and direction with round corners."""
    p = np.mean([along(walk, max(0, s + v)) for v in np.linspace(-.45, .45, 9)], 0)
    a, b = along(walk, max(0, s - .4)), along(walk, s + .4)
    return float(p[0]), float(p[1]), math.atan2(b[1] - a[1], b[0] - a[0])


def length(walk):
    return sum(math.dist(a, b) for a, b in zip(walk, walk[1:], strict=False))


def best_camera(plan, cameras, x, y):
    d = density(plan, cameras, [x], [y])[:, 0]
    k = int(d.argmax())
    return (k, float(d[k])) if d[k] > 0 else (None, 0.0)


def head(plan, camera, figures, x, y, half=.27):
    """The head as this camera records it: the real pixels, nothing sharpened."""
    u, v = camera.project(x, y, 1.62)
    r = max(3, round(half * camera.ppm(x, y, 1.62)))
    w, h = camera.pixels
    x0, y0 = min(max(0, round(u) - r), w - 2 * r), min(max(0, round(v) - r), h - 2 * r)
    return Image.fromarray(camera_picture(plan, camera, figures, w, h, (x0, y0, 2 * r, 2 * r)))


def tag(im, x, y, text, fill, size=24, fg="#0a0d18"):
    d = ImageDraw.Draw(im)
    f = font(size)
    w = d.textlength(text, font=f)
    x = min(max(x, w / 2 + 14), im.width - w / 2 - 14)
    d.rounded_rectangle([x - w / 2 - 10, y - size * .75, x + w / 2 + 10, y + size * .75], 7, fill=fill, outline="#0a0d18", width=2)
    d.text((x, y), text, font=f, fill=fg, anchor="mm")


def ring(im, view, x, y, c, r=.42):
    p = [project(view, im.width, im.height, (x + r * math.cos(a), y + r * math.sin(a), .02)) for a in np.linspace(0, 2 * math.pi, 40)]
    ImageDraw.Draw(im).line(p, fill=c, width=4, joint="curve")


def numbers_on(im, view, cameras):
    """The number hangs where the camera hangs. A line goes down to its place on the wall, without it a camera
    beside the fitting rooms seems to hang inside."""
    d = ImageDraw.Draw(im)
    used = []
    for i, c in enumerate(cameras, 1):
        u, v = project(view, im.width, im.height, (c.x, c.y, c.z))
        u, v = min(max(u, 17), im.width - 17), min(max(v, 17), im.height - 17)
        while any(abs(u - a) < 30 and abs(v - b) < 30 for a, b in used):        # two cameras in one corner: numbers side by side
            u += 32
        used.append((u, v))
        a, b = project(view, im.width, im.height, (c.x, c.y, 0))
        d.line([(a, b), (u, v)], fill="#ffffff", width=3)
        d.ellipse([a - 5, b - 5, a + 5, b + 5], fill="#ffffff", outline="#0a0d18")
        d.ellipse([u - 15, v - 15, u + 15, v + 15], fill="#ffffff", outline="#0a0d18", width=2)
        d.text((u, v), str(i), font=font(20), fill="#000080", anchor="mm")


def better(plan):
    """The first guess, the steps of the exchange with three cameras, then with a fourth, at the end the best of all starts."""
    table, steps = improve(plan)
    four = [[*steps[-1], table.greedy(4, steps[-1])[-1]]]
    four = table.exchange(four[0])
    free = Table.build(plan, places(plan))
    best = [free.cameras[i] for i in free.search(4)]
    three, four = ([[table.cameras[i] for i in s] for s in part] for part in (steps, four))
    return three, four, best


def cached(name, make):
    BUILD.mkdir(exist_ok=True)
    f = BUILD / f"{name}.pickle"
    if not f.exists():
        f.write_bytes(pickle.dumps(make()))
    return pickle.loads(f.read_bytes())


def empty_shop(plan, cameras, view, w=W, h=H):
    """What does not change while the person walks: the picture without him and the light in the air."""
    fog = haze(plan, cameras, w, h, view)
    return night(plan, cameras, [capybara(2.0, 4.45, 1.0, .1)], w, h, view, fog=fog), fog


def scene(plan, cameras, x, y, yaw, phase, view, still, w=W, h=H):
    """One moment: the shop from above, the class of the person and the head in the best camera."""
    k, ppm = best_camera(plan, cameras, x, y)
    name = class_of(ppm) if k is not None else None
    gaze = None if k is None else math.atan2(cameras[k].y - y, cameras[k].x - x)
    if gaze is not None:                    # the head turns to the camera, but not further than a neck allows
        turn = (gaze - yaw + math.pi) % (2 * math.pi) - math.pi
        gaze = yaw + max(-1.35, min(1.35, turn))
    animal = capybara(2.0, 4.45, 1.0, .1)
    who = [person(x, y, yaw, phase, gaze), animal]
    base, fog = still
    im = base.copy()
    part = frame_of(lambda p: project(view, w, h, p), x, y, w, h)
    if part:
        a, b, c, d = part
        im[b:b + d, a:a + c] = night(plan, cameras, who, w, h, view, marks=[0 if name is None else NAMES.index(name) + 1], window=part, fog=fog)
    im = Image.fromarray(im)
    c = colour(name)
    ring(im, view, x, y, c)
    numbers_on(im, view, cameras)
    u, v = project(view, w, h, (x, y, 2.05))
    tag(im, u, v - 14, WORDS[name], c, fg="#ffffff" if name in (None, "observe", "detect") else "#0a0d18")
    face = None if k is None else head(plan, cameras[k], who, x, y)
    return {"im": im, "face": face, "camera": k, "ppm": ppm, "class": name}


def story_frames(plan, part):
    view = overview(plan, W / H)
    total = length(plan.walk) - .5
    out = []
    n = 46
    cameras = better(plan)[2] if part else plan.cameras
    s = summary(plan, cameras)
    still = empty_shop(plan, cameras, view)
    for i in range(n):
        d = .5 + total * i / (n - 1)
        x, y, yaw = step(plan.walk, d)
        f = scene(plan, cameras, x, y, yaw, d * 4.4, view, still)
        out.append({**f, "part": part, "blind": s["blind_m2"], "count": len(cameras)})
    return out


def both_walks():
    plan = Plan.load(ROOT / "plans/shop.yaml")
    return [f for part in (0, 1) for f in cached(f"story{part}", lambda part=part: story_frames(plan, part))]


def side_window(s, x, y, w, f, h=196):
    """The head in the recording and what the density means."""
    c = s.window(x, y, w, h, "in the recording", "camera")
    q = min(c.w - 4, c.h - 4)
    b = Box(c.x + (c.w - q) // 2, c.y + 2, q, q)
    if f["face"] is None:
        im = Image.new("RGB", (2 * q, 2 * q), (18, 20, 28))
        d = ImageDraw.Draw(im)
        d.text((q, q - 16), "no camera", font=font(34), fill=RED, anchor="mm")
        d.text((q, q + 24), "sees this place", font=font(24), fill="#b8bdca", anchor="mm")
    else:
        im = f["face"].resize((2 * q, 2 * q), Image.NEAREST)
    s.foto(b, im)


def bar(s, box, ppm):
    """Pixels per metre on a scale with the four classes."""
    s.sunken(box, o.BLACK)
    i = box.pad(3)
    lo, hi = math.log(20), math.log(700)

    def pos(v):
        return int(i.w * (math.log(max(v, 20)) - lo) / (hi - lo))
    marks = [(c[0], c[1]) for c in CLASSES[1:]] + [("", 700)]
    for (name, a), (_, b) in zip(marks, marks[1:], strict=False):
        col = colour(name)
        dim = tuple(v // 4 for v in col)
        s.rect(Box(i.x + pos(a), i.y, pos(b) - pos(a) - 1, i.h), dim)
        if ppm > a:
            s.rect(Box(i.x + pos(a), i.y, min(pos(ppm), pos(b) - 1) - pos(a), i.h), col)


def story_picture(f):
    s = Ostry(840, 362)
    c = s.window(6, 6, W // 2 + 10, H // 2 + 46, "First guess: a camera in every free corner" if f["part"] == 0 else "Places found by the program", "camera", status=[f"{f['count']} cameras", f"blind: {f['blind']:.1f} m2 of 153 m2", "dark: nobody sees a face there"])
    s.foto(Box(c.x + 1, c.y + 1, W // 2, H // 2), f["im"])
    x = W // 2 + 22
    w = 840 - x - 6
    side_window(s, x, 6, w, f, 222)
    c = s.window(x, 232, w, 124, "what it is good for", "info")
    name = f["class"]
    s.text(c.x + 8, c.y + 5, WORDS[name], "h2", {None: o.RED, "observe": o.BLUE, "recognise": (150, 88, 0), "identify": (0, 110, 50)}.get(name, o.NAVY))
    s.text(c.x + 8, c.y + 33, f"{f['ppm']:.0f} pixels per metre, camera {f['camera'] + 1}" if name else "walks behind the shelf unseen", "ui")
    bar(s, Box(c.x + 6, c.y + 52, c.w - 12, 16), f["ppm"])
    for v, t in ((25, "25"), (62.5, "62.5"), (125, "125"), (250, "250 px/m")):
        s.text(c.x + 5 + int((c.w - 18) * (math.log(v) - math.log(20)) / math.log(35)), c.y + 70, t, "small")
    return s.gotowa()


def story():
    fr = [f for part in (0, 1) for f in both_walks()[46 * part + 1:46 * part + 45]]       # without the step through the door
    frames = [story_picture(f) for f in fr]
    ms = [150] * len(frames)
    ms[0], ms[43], ms[-1] = 600, 900, 1800
    print("story", zapisz(frames, ASSETS / "walk.webp", ms, quality=74, kmin=3, kmax=5) / 1e6)
    return frames, ms


def search_frames(plan):
    three, four, best = better(plan)
    view = overview(plan, W / H)
    out = []

    def picture(cameras, text, hold):
        key = hashlib.sha256(repr(list(cameras)).encode()).hexdigest()[:16]
        im = cached(f"top-{key}", lambda: Image.fromarray(night(plan, cameras, [capybara(2.0, 4.45, 1.0, .1)], W, H, view))).copy()
        numbers_on(im, view, cameras)
        out.append({"im": im, "text": text, "ms": hold, **{k: v for k, v in summary(plan, cameras).items() if k in ("blind_m2", "enough_share", "private_seen_m2")}, "count": len(cameras)})

    picture(plan.cameras, "first guess", 1800)
    every = [*three, four[0], *four[1:]]
    for a, b in zip(every, every[1:], strict=False):
        if len(b) > len(a):
            picture(b, "a fourth camera", 1100)
            continue
        k = next(i for i in range(len(a)) if a[i] != b[i])
        turn = (b[k].yaw - a[k].yaw + 180) % 360 - 180
        text = f"camera {k + 1} saw into the fitting rooms and has to move" if looks_inside(plan, [a[k]])[0] else f"camera {k + 1} moves"
        for t in (.2, .4, .6, .8, 1):
            u = t * t * (3 - 2 * t)
            c = a[k].at(a[k].x + (b[k].x - a[k].x) * u, a[k].y + (b[k].y - a[k].y) * u, a[k].yaw + turn * u, a[k].tilt + (b[k].tilt - a[k].tilt) * u)
            row = list(a)
            row[k] = b[k] if t == 1 else c
            picture(row, text, 120 if t < 1 else 1100)
    out[-1]["text"], out[-1]["ms"] = "no single move helps any more", 3400
    if set(best) != set(every[-1]):
        picture(best, "the best of 31 starts", 3400)
    return out


def search():
    fr = search_frames(Plan.load(ROOT / "plans/shop.yaml"))
    frames, ms, done = [], [], []
    bars, top = sum(f["ms"] > 500 for f in fr), max(f["blind_m2"] for f in fr)
    for f in fr:
        s = Ostry(840, 362)
        c = s.window(6, 6, W // 2 + 10, H // 2 + 46, "search.exe", "scope", status=[f"{f['count']} cameras", f["text"]])
        s.foto(Box(c.x + 1, c.y + 1, W // 2, H // 2), f["im"])
        x = W // 2 + 22
        w = 840 - x - 6
        c = s.window(x, 6, w, 200, "blind area", "chart")
        s.text(c.x + 8, c.y + 2, f"{f['blind_m2']:.1f} m2", "h1s", o.RED if f["blind_m2"] > 8 else (0, 110, 50))
        if f["ms"] > 500:
            done.append(f["blind_m2"])
        b = Box(c.x + 6, c.y + 42, c.w - 12, c.h - 50)
        s.sunken(b, o.WHITE)
        now = done if f["ms"] > 500 else [*done, f["blind_m2"]]
        gap = (b.w - 12) // bars
        for i, v in enumerate(now):
            h = int(v / top * (b.h - 24))
            s.rect(Box(b.x + 8 + i * gap, b.b - 5 - h, gap - 4, h), o.RED if v > 8 else (30, 150, 80))
            s.text(b.x + 8 + i * gap + (gap - 4) // 2, b.b - 18 - h, f"{v:.1f}", "small", anchor="ma")
        c = s.window(x, 210, w, 146, "result", "info")
        s.lines(c.x + 8, c.y + 5, ["good enough for its place:", "", "looks into fitting rooms:"], "ui", step=22)
        s.text(c.x + 8, c.y + 23, f"{100 * f['enough_share']:.1f} % of the floor", "leadb", o.NAVY)
        v = f["private_seen_m2"]
        s.text(c.x + 8, c.y + 67, f"yes, {v:.{1 if v >= .05 else 2}f} m2" if v else "no", "leadb", o.RED if v else (0, 110, 50))
        frames.append(s.gotowa())
        ms.append(f["ms"])
    print("search", zapisz(frames, ASSETS / "search.webp", ms, quality=76, kmin=3, kmax=5) / 1e6)
    return frames, ms


def lines_frames(plan, n=84):
    """A drawn person in the picture of camera 1 with a line, a zone and the movement in the zone."""
    camera = plan.cameras[1]
    walk = [[6.4, 1.5], [3.7, 1.6], [3.2, 2.6], [3.2, 4.8], [3.3, 6.5], [5.6, 6.65], [3.3, 6.4], [3.2, 4.4], [3.1, 2.6], [1.4, 1.9], [.9, 1.8]]
    line = Line((1.0, 3.2), (3.9, 3.2))
    zone_xy = [(2.5, 3.6), (3.9, 3.6), (3.9, 6.1), (2.5, 6.1)]
    zone = Zone(zone_xy)
    w, h = 1080, 608
    k = w / camera.pixels[0]
    flat = [tuple(k * v for v in camera.project(x, y, .01)) for x, y in zone_xy]
    ends = [tuple(k * v for v in camera.project(*line.a, .01)), tuple(k * v for v in camera.project(*line.b, .01))]
    xs, ys = [p[0] for p in flat], [p[1] for p in flat]
    motion = Motion((max(0, int(min(xs))), max(0, int(min(ys)) - 120), int(max(xs)), int(max(ys))), sensitivity=70, threshold=6)
    animal = capybara(2.0, 4.45, 1.0, .1)
    out, events, flash = [], [], {"line": 0, "zone": 0}
    total = length(walk) - .3
    base = camera_picture(plan, camera, [animal], w, h)
    motion.step(-1, np.asarray(Image.fromarray(base).convert("L")))
    for i in range(n):
        t = i / 6
        x, y, yaw = step(walk, .15 + total * i / (n - 1))
        im = base.copy()
        part = frame_of(lambda p: (lambda q: None if q is None else (q[0] * k, q[1] * k))(camera.project(*p)), x, y, w, h)
        if part:
            a, b, c, d = part
            im[b:b + d, a:a + c] = camera_picture(plan, camera, [person(x, y, yaw, i * .95), animal], w, h, part)
        im = Image.fromarray(im)
        moved = motion.step(t, np.asarray(im.convert("L")))
        got = line.step((x, y))
        if got:
            events.append((t, f"line {got[0]} to {got[1]}"))
            flash["line"] = 5
        if zone.step((x, y)):
            events.append((t, "somebody in the zone"))
            flash["zone"] = 5
        if moved:
            events.append((t, "movement"))
        over = Image.new("RGBA", im.size)
        d = ImageDraw.Draw(over)
        d.polygon(flat, fill=(226, 44, 60, 110) if zone.inside else (255, 200, 40, 60), outline=(255, 200, 40, 255), width=4)
        d.line(ends, fill=(255, 60, 70, 255) if flash["line"] else (60, 240, 130, 255), width=7)
        for p in ends:
            d.ellipse([p[0] - 7, p[1] - 7, p[0] + 7, p[1] + 7], fill=(255, 255, 255, 255))
        im = Image.alpha_composite(im.convert("RGBA"), over).convert("RGB")
        flash = {a: max(0, b - 1) for a, b in flash.items()}
        out.append({"im": im, "events": list(events), "level": motion.level, "t": t})
    return out


def lines():
    fr = cached("lines", lambda: lines_frames(Plan.load(ROOT / "plans/shop.yaml")))
    frames, ms = [], []
    for i, f in enumerate(fr):
        s = Ostry(840, 362)
        c = s.window(6, 6, W // 2 + 10, H // 2 + 46, "camera picture, drawn", "camera", status=["green: a line", "yellow: a zone at the till", f"{f['t']:.1f} s"])
        s.foto(Box(c.x + 1, c.y + 1, W // 2, H // 2), f["im"])
        x = W // 2 + 22
        w = 840 - x - 6
        c = s.window(x, 6, w, 224, "Alarm", "warning")
        s.sunken(Box(c.x + 2, c.y + 2, c.w - 4, c.h - 4), o.WHITE)
        for j, (t, text) in enumerate(f["events"][-11:]):
            if j == len(f["events"][-11:]) - 1:
                s.rect(Box(c.x + 5, c.y + 6 + j * 16, c.w - 10, 16), o.GOLD)
            s.text(c.x + 10, c.y + 7 + j * 16, f"{t:4.1f} s", "mono")
            s.text(c.x + 66, c.y + 7 + j * 16, text, "ui")
        c = s.window(x, 234, w, 122, "movement in the zone", "wave")
        b = Box(c.x + 3, c.y + 3, c.w - 6, c.h - 6)
        s.sunken(b, o.BLACK)
        i0 = max(0, i - 78)
        for m, g in enumerate(fr[i0:i + 1]):
            v = min(g["level"], 30) / 30
            hh = int(v * (b.h - 8))
            if hh:
                s.rect(Box(b.x + 5 + m * 3, b.b - 3 - hh, 2, hh), o.RED if g["level"] >= 6 else o.GREEN)
        y = b.b - 3 - int(6 / 30 * (b.h - 8))
        s.d.line([(b.x + 3, y), (b.r - 4, y)], fill=o.WHITE)
        frames.append(s.gotowa())
        ms.append(130)
    ms[-1] = 2500
    print("lines", fr[-1]["events"], zapisz(frames, ASSETS / "alarms.webp", ms, quality=74, kmin=3, kmax=5) / 1e6)
    return frames, ms


def faces():
    """The same head at the limit of every class, with the real number of pixels."""
    plan = Plan.load(ROOT / "plans/shop.yaml")
    plan.boxes, plan.size, plan.private, plan.closed = [], (60, 6), [], []
    camera = plan.lens.at(.05, 3, 0, 5)
    text = {"detect": "somebody is there", "observe": "clothes, what he does", "recognise": "I know this person", "identify": "a stranger can be named"}
    s = Ostry(840, 292)
    c = s.window(6, 6, 828, 280, "One face, four distances, camera of 1920 x 1080 with a lens of 2.8 mm", "camera", status=["real number of pixels, nothing sharpened", "calculated picture"])
    q = 196
    for i, (name, limit) in enumerate(CLASSES[1:]):
        d = camera.reach(name)
        x = camera.x + d
        im = head(plan, camera, [person(x, 3, math.pi)], x, 3, .30).resize((2 * q, 2 * q), Image.NEAREST)
        bx = c.x + 6 + i * 204
        s.foto(Box(bx, c.y + 3, q, q), im)
        s.rect(Box(bx, c.y + 3 + q, q, 32), tuple(v // 3 for v in colour(name)))
        s.text(bx + 6, c.y + 5 + q, f"{name}: {limit:g} px/m, {d:.0f} m", "uib", o.WHITE)
        s.text(bx + 6, c.y + 19 + q, text[name], "ui", o.WHITE)
    Image.fromarray(s.gotowa()).save(ASSETS / "faces.png", optimize=True)


def privacy():
    """Camera 2 of the first guess looks into the fitting rooms. Left as it records, right with the masks of the program."""
    plan = Plan.load(ROOT / "plans/shop.yaml")
    camera = plan.cameras[1]
    w, h = 808, 454
    raw = Image.fromarray(camera_picture(plan, camera, [capybara(2.0, 4.45, 1.0, .1), person(14.6, 2.0, 2.6, .8, 3.3)], w, h))
    k = w / camera.pixels[0]
    done = paint(raw, [[(x * k, y * k) for x, y in m] for m in masks(plan, camera)], label="private")
    s = Ostry(840, 292)
    for i, (im, title, text) in enumerate(((raw, "camera 2 of the first guess", "the fitting rooms are in the picture"), (done, "the same camera with masks", "one colour, nothing left to reconstruct"))):
        c = s.window(6 + 416 * i, 6, 412, 280, title, "camera", status=[text])
        s.foto(Box(c.x, c.y + 1, w // 2, h // 2), im)
    Image.fromarray(s.gotowa()).save(ASSETS / "masks.png", optimize=True)


def banner():
    fr = both_walks()
    half = len(fr) // 2
    pick = [*range(8, 34, 1), *range(half + 8, half + 34, 1)]
    frames, ms = [], []
    for i in pick:
        f = fr[i]
        s = Ostry(840, 280)
        c = s.window(8, 8, 226, 236, "cctv-planner", "camera", status=["the light is what cameras see"])
        s.text(c.x + 10, c.y + 4, "Where to", "h1s", o.NAVY)
        s.text(c.x + 10, c.y + 36, "put cameras", "h1s", o.NAVY, 32)
        s.lines(c.x + 11, c.y + 76, ["Describe the room, and the", "program finds places for the", "cameras, shows the blind", "corners and says how many", "days fit on the disk."], "ui", step=16)
        s.text(c.x + 11, c.y + 162, f"blind: {f['blind']:.1f} m2", "leadb", o.RED if f["part"] == 0 else (0, 110, 50))
        w = s.window(240, 8, 392, 236, "first guess, 3 cameras" if f["part"] == 0 else f"places found by the program, {f['count']} cameras", "scope")
        k = (2 * (w.w - 2)) / W
        im = f["im"].resize((2 * (w.w - 2), round(H * k)), Image.LANCZOS)
        s.foto(Box(w.x + 1, w.y + 1, w.w - 2, w.h - 2), im.crop((0, 0, im.width, 2 * (w.h - 2))))
        side_window(s, 638, 8, 194, f, 194)
        name = f["class"]
        r = Box(638, 206, 194, 38)
        s.raised(r)
        s.rect(Box(r.x + 4, r.y + 4, 14, 30), colour(name))
        s.text(r.x + 25, r.y + 4, WORDS[name], "leadb")
        s.text(r.x + 25, r.y + 21, f"{f['ppm']:.0f} pixels per metre" if name else "behind the shelf", "small")
        s.taskbar([("camera", "cctv-planner"), ("scope", "shop.yaml"), ("chart", "disk")], clock="03:20", active=1)
        frames.append(s.gotowa())
        ms.append(170)
    ms[len(ms) // 2 - 1], ms[-1] = 900, 1800
    print("banner", zapisz(frames, ASSETS / "banner.webp", ms, quality=74, kmin=3, kmax=5) / 1e6)
    return frames, ms


def mp4(out, *names):
    """The films as H.264 for the release, all of them or only walk, search, alarms."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for name, make in (("walk", story), ("search", search), ("alarms", lines)):
        if names and name not in names:
            continue
        frames, ms = make()
        h, w = frames[0].shape[:2]
        p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", "20", "-i", "-", "-an", "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-map_metadata", "-1", str(out / f"cctv_{name}.mp4")], stdin=subprocess.PIPE)
        for f, t in zip(frames, ms, strict=True):
            for _ in range(max(1, round(t / 50))):
                p.stdin.write(f.tobytes())
        p.stdin.close()
        if p.wait():
            raise SystemExit("ffmpeg failed")


def main():
    jobs = {"story": story, "search": search, "lines": lines, "faces": faces, "privacy": privacy, "banner": banner, "mp4": mp4}
    if len(sys.argv) < 2 or sys.argv[1] not in jobs:
        raise SystemExit(__doc__)
    ASSETS.mkdir(parents=True, exist_ok=True)
    jobs[sys.argv[1]](*sys.argv[2:])


if __name__ == "__main__":
    main()
