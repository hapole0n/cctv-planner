"""Privacy masks: where a private place lies in the picture of a camera, and how it is painted over."""
from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from PIL import Image, ImageDraw

from .camera import Camera
from .plan import Plan
from .vision import area

NEAR = 0.05


def hull(points: Sequence[tuple[float, float]]) -> list[tuple[float, float]]:
    p = sorted(set(points))
    if len(p) < 3:
        return list(p)

    def half(q):
        out: list[tuple[float, float]] = []
        for v in q:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (v[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (v[0] - out[-2][0]) <= 0:
                out.pop()
            out.append(v)
        return out[:-1]
    return half(p) + half(p[::-1])


def mask_of(camera: Camera, rect: Sequence[float], height: float) -> list[tuple[float, float]]:
    """Outline in pixels of a room from the floor to a height, cut to the picture. Empty when it is outside.

    The outline covers the room also where a wall already hides it: a mask must be too large rather than too small.
    """
    x0, y0, x1, y1 = rect
    corners = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (0.0, height)]
    points = [p for p in corners if camera.local(*p)[0] >= NEAR]
    for i, a in enumerate(corners):
        for b in corners[i + 1:]:
            if sum(u != v for u, v in zip(a, b, strict=True)) != 1:
                continue
            da, db = camera.local(*a)[0], camera.local(*b)[0]
            if (da - NEAR) * (db - NEAR) < 0:       # an edge that passes the plane of the lens
                t = (NEAR * 1.001 - da) / (db - da)
                points.append(tuple(u + t * (v - u) for u, v in zip(a, b, strict=True)))
    flat = hull([camera.project(*p) for p in points])
    w, h = camera.pixels
    return clip(flat, (0, 0, w, h)) if len(flat) > 2 else []


def clip(polygon: Sequence[tuple[float, float]], box: tuple[float, float, float, float]) -> list[tuple[float, float]]:
    """Sutherland and Hodgman: the part of a polygon inside a rectangle."""
    out = list(polygon)
    for axis, limit, keep in ((0, box[0], 1), (0, box[2], -1), (1, box[1], 1), (1, box[3], -1)):
        src, out = out, []
        for i, p in enumerate(src):
            q = src[i - 1]
            pin, qin = (p[axis] - limit) * keep >= 0, (q[axis] - limit) * keep >= 0
            if pin != qin:
                t = (limit - q[axis]) / (p[axis] - q[axis])
                out.append((q[0] + t * (p[0] - q[0]), q[1] + t * (p[1] - q[1])))
            if pin:
                out.append(p)
    return out


def masks(plan: Plan, camera: Camera, height: float = 2.1) -> list[list[tuple[float, float]]]:
    """One outline per private place that lies in the picture, whether or not a wall stands in front."""
    return [m for m in (mask_of(camera, r, height) for r in plan.private) if len(m) > 2]


def paint(picture: Image.Image, polygons: Sequence[Sequence[tuple[float, float]]], colour=(0, 0, 128), label: str = "") -> Image.Image:
    """Fills the outlines with one colour. Blur can be calculated back in part, a filled area cannot."""
    out = picture.convert("RGB")
    d = ImageDraw.Draw(out)
    for p in polygons:
        d.polygon([tuple(v) for v in p], fill=colour)
    if label and polygons:
        x, y = np.array(max(polygons, key=area)).T
        d.text(((x.min() + x.max()) / 2, (y.min() + y.max()) / 2), label, fill=(255, 255, 255), anchor="mm", font_size=max(12, picture.width // 60))
    return out
