"""Cleans the photos of the laboratory and puts them into windows. The originals stay private.

python tools/photos.py STATION.jpg CAMERA.jpg ZONE.jpg
python tools/photos.py lists      only the alarm lists, their photos are in coursework/lab1
Faces, the screen and the printed instruction are painted over with cctvplan.masks, small print in the colour of its paper.
Nothing is blurred: a blur can partly be calculated back.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools/style")]
import okna as o  # noqa: E402
from okna import Box  # noqa: E402
from ostre import Ostry  # noqa: E402

from cctvplan.masks import paint  # noqa: E402

ASSETS = ROOT / "docs/assets"


def read(path):
    return ImageOps.exif_transpose(Image.open(path)).convert("RGB")


def scaled(polygons, k, dx=0, dy=0):
    return [[(x * k + dx, y * k + dy) for x, y in p] for p in polygons]


def blank(im, polygons):
    """Fills every outline with the colour of the paper in it."""
    a = np.asarray(im)
    for p in polygons:
        m = Image.new("L", im.size)
        ImageDraw.Draw(m).polygon(p, fill=255)
        paper = np.percentile(a[np.asarray(m) > 0], 75, axis=0)
        im = paint(im, [p], tuple(int(v) for v in paper))
    return im


def station(path):
    """People behind the window, the screen with three faces, the printed instruction."""
    k = 3024 / 1400
    a = read(path)
    a = paint(a, scaled([[(606, 868), (990, 914), (974, 1274), (586, 1162)], [(476, 670), (600, 670), (600, 792), (476, 792)], [(958, 655), (1106, 655), (1106, 775), (958, 775)], [(76, 1632), (222, 1502), (318, 1512), (490, 1636), (240, 1828)]], k), label="")
    return a.crop((0, round(640 * k), 3024, round(1840 * k)))


def camera(path):
    k, dx, dy = .5, 415, 190
    a = read(path)
    a = blank(a, scaled([[(0, 0), (66, 0), (66, 112), (0, 110)], [(138, 0), (404, 0), (399, 98), (300, 119), (136, 118)],
                         [(941, 72), (1106, 73), (1078, 127), (1055, 136), (1055, 191), (991, 192)], [(1212, 74), (1242, 74), (1319, 189), (1146, 190), (1164, 136)],
                         [(1362, 168), (1545, 168), (1545, 254), (1426, 252)]], k, dx, dy))
    a = paint(a, scaled([[(46, 184), (268, 124), (294, 146), (62, 208)]], k, dx, dy), (233, 232, 229))
    return a.crop((dx, dy, dx + 770, dy + 660))


def zone(path):
    """The window with the zone of the movement detection. The channel name on the left is painted over."""
    a = read(path)
    k = 4 / 3
    a = paint(a, scaled([[(121, 253), (318, 253), (318, 706), (118, 703)]], k, 1000, 950), (72, 74, 80))
    return a.crop((1000 + 90, 950 + 80, 1000 + 1890, 950 + 1240))


def window(s, x, y, w, im, title, status):
    h = round(w * im.height / im.width)
    c = s.window(x, y, w + 10, h + 48, title, "camera_photo", status=status)
    s.foto(Box(c.x + 1, c.y + 1, w, h), im.resize((2 * w, 2 * h), Image.LANCZOS))
    return h + 48


def lists():
    """The photos of both alarm lists, not changed, only cut."""
    a, b = (read(ROOT / "coursework/lab1" / n) for n in ("r08b_alarm_5.jpg", "r09_alarm_7.jpg"))
    b = b.crop((0, 0, b.width, round(b.height * .56)))
    w = 806
    s = Ostry(840, sum(round(w * v.height / v.width) + 48 for v in (a, b)) + 18)
    y = 6
    for im, title, text in ((a, "photo: the camera after five alarms", ["its clock was not set and shows the year 2000"]), (b, "photo: the camera after seven alarms", ["laboratory 1, November 2026"])):
        y += window(s, 12, y, w, im, title, text) + 6
    Image.fromarray(s.gotowa()).save(ASSETS / "lists.jpg", quality=84)


def main():
    if sys.argv[1:] == ["lists"]:
        return lists()
    a, b, c = station(sys.argv[1]), camera(sys.argv[2]), zone(sys.argv[3])
    s = Ostry(840, 410)
    window(s, 6, 6, 404, a, "laboratory 1", ["our camera, masks drawn by this program"])
    window(s, 430, 6, 394, b, "laboratory 2", ["camera, router, cables"])
    Image.fromarray(s.gotowa()).save(ASSETS / "lab.jpg", quality=88)
    h = round(560 * c.height / c.width)
    s = Ostry(582, h + 60, o.TEAL)
    window(s, 6, 6, 560, c, "the zone we set in the camera", ["sensitivity 25", "threshold 47", "red bars: above the threshold"])
    Image.fromarray(s.gotowa()).save(ASSETS / "zone.jpg", quality=86)
    lists()


if __name__ == "__main__":
    main()
