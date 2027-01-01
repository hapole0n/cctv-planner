"""A small ray tracer for two pictures: the shop at night from above, where the only light is what the cameras see,
and the picture of one camera with its real number of pixels."""
from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np
from numba import njit, prange

from .camera import Camera
from .plan import Plan
from .vision import blocked, density_at, rows

PLAIN, SHELF, FRIDGE, CLOTHES, LIT = 0, 1, 2, 3, 4
#: colour of the light for monitor, detect, observe, recognise, identify
LIGHT = np.array([(0.30, 0.16, 0.55), (0.42, 0.22, 0.80), (0.12, 0.40, 1.00), (1.00, 0.62, 0.10), (0.20, 1.00, 0.55)])
LIMITS = np.array([12.5, 25.0, 62.5, 125.0, 250.0])


@njit(cache=True)
def _noise(a, b, c):
    n = (a * 73856093) ^ (b * 19349663) ^ (c * 83492791)
    n = (n ^ (n >> 13)) * 1274126177
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


@njit(cache=True, fastmath=True)
def _box(o, d, b):
    """Distance and side (0 x, 1 y, 2 z) of the first hit, inf when there is none."""
    t0, t1, side = 1e-4, 1e9, -1
    for k in range(3):
        if abs(d[k]) < 1e-12:
            if o[k] < b[k] or o[k] > b[k + 3]:
                return math.inf, -1
            continue
        u, v = (b[k] - o[k]) / d[k], (b[k + 3] - o[k]) / d[k]
        if u > v:
            u, v = v, u
        if u > t0:
            t0, side = u, k
        t1 = min(t1, v)
        if t0 > t1:
            return math.inf, -1
    return (t0, side) if side >= 0 else (math.inf, -1)


@njit(cache=True, fastmath=True)
def _capsule(o, d, c):
    """Distance to a capsule a, b, radius."""
    bx, by, bz = c[3] - c[0], c[4] - c[1], c[5] - c[2]
    ox, oy, oz = o[0] - c[0], o[1] - c[1], o[2] - c[2]
    bb = bx * bx + by * by + bz * bz
    r = c[6]
    od = ox * d[0] + oy * d[1] + oz * d[2]
    oo = ox * ox + oy * oy + oz * oz
    if bb > 1e-12:
        bd = bx * d[0] + by * d[1] + bz * d[2]
        bo = bx * ox + by * oy + bz * oz
        a = bb - bd * bd
        b = bb * od - bo * bd
        k = bb * oo - bo * bo - r * r * bb
        h = b * b - a * k
        if h < 0:
            return math.inf
        if a > 1e-12:
            t = (-b - math.sqrt(h)) / a
            y = bo + t * bd
            if 0 < y < bb:
                return t if t > 1e-4 else math.inf
            if y >= bb:
                ox, oy, oz = o[0] - c[3], o[1] - c[4], o[2] - c[5]
                od = ox * d[0] + oy * d[1] + oz * d[2]
                oo = ox * ox + oy * oy + oz * oz
    h = od * od - oo + r * r
    if h < 0:
        return math.inf
    t = -od - math.sqrt(h)
    return t if t > 1e-4 else math.inf


@njit(cache=True, fastmath=True)
def _first(o, d, boxes, caps, groups):
    best, kind, who, side = math.inf, 0, -1, -1
    for i in range(boxes.shape[0]):
        t, s = _box(o, d, boxes[i])
        if t < best:
            best, kind, who, side = t, 1, i, s
    for g in range(groups.shape[0]):
        ox, oy, oz = o[0] - groups[g, 0], o[1] - groups[g, 1], o[2] - groups[g, 2]
        od = ox * d[0] + oy * d[1] + oz * d[2]
        if od * od - (ox * ox + oy * oy + oz * oz) + groups[g, 3] ** 2 < 0:
            continue
        for i in range(int(groups[g, 4]), int(groups[g, 5])):
            t = _capsule(o, d, caps[i])
            if t < best:
                best, kind, who = t, 2, i
    return best, kind, who, side


@njit(cache=True, fastmath=True)
def _goods(kind, x, y, z, side, n0, n1, colour):
    """Colour of a shelf, a fridge or a clothes rail at a point of its surface."""
    along = x if side == 1 else y
    if kind == 1:
        if side == 2:
            return colour[0] * .8, colour[1] * .8, colour[2] * .8
        level = int(z / 0.42)
        fz = z / 0.42 - level
        if fz < .12:
            return 0.75, 0.74, 0.70
        w = 0.14 + 0.16 * _noise(level, n0, 7)
        item = int(math.floor(along / w))
        fx = along / w - item
        top = .55 + .4 * _noise(item, level, n1)
        if fz > top or fx < .07:
            return 0.10, 0.09, 0.09
        h = _noise(item // 2, level, n0 + 31)
        s = .75 + .25 * _noise(item, level, 3)
        if .35 < (fz - .12) / (top - .12) < .62:
            return .92 * s, .90 * s, .84 * s
        if h < .2:
            return .82 * s, .16 * s, .14 * s
        if h < .38:
            return .95 * s, .70 * s, .12 * s
        if h < .56:
            return .14 * s, .42 * s, .72 * s
        if h < .72:
            return .16 * s, .58 * s, .32 * s
        if h < .86:
            return .60 * s, .26 * s, .62 * s
        return .90 * s, .46 * s, .16 * s
    if kind == 2:
        if side == 2:
            return .80, .82, .84
        f = along - math.floor(along)
        if f < .05 or z < .15 or z > 1.95:
            return .78, .80, .83
        q = _noise(int(along * 9), int(z / .33), 5)
        if z / .33 - int(z / .33) > .8:
            return .55, .75, .85
        return .45 + .4 * q, .62 + .3 * q, .80
    if kind == 3:
        q = _noise(int(along * 16), n0, 11)
        if q < .3:
            return .72, .24, .28
        if q < .6:
            return .22, .30, .52
        if q < .8:
            return .80, .76, .66
        return .20, .44, .38
    return colour[0], colour[1], colour[2]


@njit(cache=True, fastmath=True)
def _beam(cams, solids, x, y, z):
    """Class 0 to 5 at a point: the best of all cameras."""
    best = 0.0
    for k in range(cams.shape[0]):
        v = density_at(cams[k], x, y, z, solids)
        best = max(best, v)
    c = 0
    while c < 5 and best >= LIMITS[c]:
        c += 1
    return c, best


@njit(cache=True, parallel=True, fastmath=True)
def _trace(view, width, height, window, aa, boxes, caps, groups, solids, cams, lamps, night, face, size, private, marks):
    x0, y0, w, h = window
    out = np.zeros((h, w, 3))
    for j in prange(h):
        o, d, p, n, a = np.zeros(3), np.zeros(3), np.zeros(3), np.zeros(3), np.zeros(3)
        for i in range(w):
            for s in range(aa * aa):
                u = (x0 + i + (s % aa + .5) / aa) / width * 2 - 1
                v = 1 - (y0 + j + (s // aa + .5) / aa) / height * 2
                norm = 0.0
                for k in range(3):
                    o[k] = view[k]
                    d[k] = view[3 + k] + view[6 + k] * u * view[12] + view[9 + k] * v * view[13]
                    norm += d[k] * d[k]
                norm = math.sqrt(norm)
                for k in range(3):
                    d[k] /= norm
                t, kind, who, side = _first(o, d, boxes, caps, groups)
                floor = False
                if d[2] < 0 and -o[2] / d[2] < t:
                    fx, fy = o[0] - o[2] / d[2] * d[0], o[1] - o[2] / d[2] * d[1]
                    if 0 <= fx <= size[0] and 0 <= fy <= size[1]:
                        t, kind, floor = -o[2] / d[2], 3, True
                if not night and d[2] > 0 and (size[2] - o[2]) / d[2] < t:
                    t, kind = (size[2] - o[2]) / d[2], 4
                if t == math.inf:
                    if night:
                        out[j, i, 0] += .012
                        out[j, i, 1] += .016
                        out[j, i, 2] += .045
                    continue
                for k in range(3):
                    p[k] = o[k] + t * d[k]
                    n[k] = 0.0
                glow = 0.0
                if kind == 1:
                    b = boxes[who]
                    n[side] = -1.0 if d[side] > 0 else 1.0
                    m = int(b[9])
                    if m in (1, 2, 3):
                        a[0], a[1], a[2] = _goods(m, p[0], p[1], p[2], side, int(b[0] * 10) + (17 if n[side] > 0 else 0), int(b[1] * 10), b[6:9])
                    else:
                        a[0], a[1], a[2] = b[6], b[7], b[8]
                    if m == 4:
                        glow = 1.0
                elif kind == 2:
                    c = caps[who]
                    bx, by, bz = c[3] - c[0], c[4] - c[1], c[5] - c[2]
                    bb = bx * bx + by * by + bz * bz
                    q = 0.0
                    if bb > 1e-12:
                        q = min(1.0, max(0.0, ((p[0] - c[0]) * bx + (p[1] - c[1]) * by + (p[2] - c[2]) * bz) / bb))
                    n[0], n[1], n[2] = (p[0] - c[0] - q * bx) / c[6], (p[1] - c[1] - q * by) / c[6], (p[2] - c[2] - q * bz) / c[6]
                    a[0], a[1], a[2] = c[7], c[8], c[9]
                elif kind == 3:
                    n[2] = 1.0
                    q = .60 + .05 * _noise(int(p[0] * 2), int(p[1] * 2), 1)
                    e = min(p[0] * 2 % 1.0, p[1] * 2 % 1.0)
                    if e < .035:
                        q *= .82
                    a[0], a[1], a[2] = q, q * .97, q * .92
                else:
                    n[2] = -1.0
                    q = .80 if min(p[0] / .6 % 1.0, p[1] / .6 % 1.0) > .03 else .6
                    a[0], a[1], a[2] = q, q, q
                if night and kind == 3:
                    a[0] = a[1] = a[2] = a[0]
                x, y, z = p[0] + n[0] * .01, p[1] + n[1] * .01, p[2] + n[2] * .01
                if night:
                    moon = .035 + .085 * max(0.0, -.35 * n[0] - .5 * n[1] + .79 * n[2])
                    r, g, f = moon * .62, moon * .78, moon * 1.35
                    hatch = False
                    if floor:
                        for q in range(private.shape[0]):
                            if private[q, 0] <= x <= private[q, 2] and private[q, 1] <= y <= private[q, 3]:
                                hatch = True
                    if kind == 2 and marks[who] >= 0:
                        c, best = int(marks[who]), 400.0
                        r, g, f = .22, .22, .26
                    else:
                        c, best = _beam(cams, solids, x, y, face if floor else z)
                    if c:
                        power = .62 + .38 * min(1.0, best / 400)
                        if not floor:
                            power *= 1.25
                        r += LIGHT[c - 1, 0] * power
                        g += LIGHT[c - 1, 1] * power
                        f += LIGHT[c - 1, 2] * power
                    if hatch and ((x + y) * 3) % 1.0 < .42:
                        a[0], a[1], a[2] = (.95, .15, .15)
                        r, g, f = r + .45, g + .45, f + .45
                    if glow > 0:
                        r, g, f = 1.0, 1.0, 1.0
                else:
                    r = .34 + .10 * n[2] + .05 * n[0]
                    for k in range(lamps.shape[0]):
                        lx, ly, lz = lamps[k, 0] - x, lamps[k, 1] - y, lamps[k, 2] - z
                        dist = math.sqrt(lx * lx + ly * ly + lz * lz)
                        cosine = (n[0] * lx + n[1] * ly + n[2] * lz) / dist
                        if cosine > 0 and not blocked(x, y, z, lamps[k, 0], lamps[k, 1], lamps[k, 2], solids):
                            r += 2.1 * cosine * (.35 + .65 * lz / dist) / (2.0 + dist * dist)
                    g, f = r * .985, r * .95
                    if glow > 0:
                        r, g, f = 1.2, 1.2, 1.2
                out[j, i, 0] += a[0] * r
                out[j, i, 1] += a[1] * g
                out[j, i, 2] += a[2] * f
    return out / (aa * aa)


@njit(cache=True, parallel=True, fastmath=True)
def _haze(view, w, h, boxes, caps, groups, solids, cams, size):
    """Faint light in the air of the beams, added along every line of sight."""
    out = np.zeros((h, w, 3))
    for j in prange(h):
        o, d = np.zeros(3), np.zeros(3)
        for i in range(w):
            u, v = (i + .5) / w * 2 - 1, 1 - (j + .5) / h * 2
            for k in range(3):
                o[k] = view[k]
                d[k] = view[3 + k] + view[6 + k] * u * view[12] + view[9 + k] * v * view[13]
            q = math.sqrt(d[0] ** 2 + d[1] ** 2 + d[2] ** 2)
            for k in range(3):
                d[k] /= q
            t = min(_first(o, d, boxes, caps, groups)[0], -o[2] / d[2] if d[2] < 0 else math.inf)
            near = (size[2] - .3 - o[2]) / d[2] if d[2] < 0 else 0.0
            for s in range(14):
                z = near + (t - near) * (s + .5) / 14
                x, y = o[0] + d[0] * z, o[1] + d[1] * z
                if z <= 0 or not (0 < x < size[0] and 0 < y < size[1]):
                    continue
                for c in range(cams.shape[0]):
                    if density_at(cams[c], x, y, o[2] + d[2] * z, solids) > 0:
                        out[j, i, 0] += .0022
                        out[j, i, 1] += .0030
                        out[j, i, 2] += .0040
    return out


def look(eye, target, fov: float, aspect: float) -> np.ndarray:
    """A view from a point to a point, horizontal angle in degrees."""
    f = np.subtract(target, eye).astype(float)
    f /= np.linalg.norm(f)
    r = np.cross(f, (0, 0, 1.0))
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    k = math.tan(math.radians(fov / 2))
    return np.array([*eye, *f, *r, *u, k, k / aspect], float)


def of_camera(c: Camera) -> np.ndarray:
    return np.array(c.row()[:14], float)


def project(view: np.ndarray, width: int, height: int, p) -> tuple[float, float]:
    d = np.subtract(p, view[:3])
    z = d @ view[3:6]
    return (1 + d @ view[6:9] / z / view[12]) / 2 * width, (1 - d @ view[9:12] / z / view[13]) / 2 * height


WALL = (.78, .80, .84)


def furniture(plan: Plan, cut: float | None = None, cameras: Sequence[Camera] = ()) -> np.ndarray:
    """Boxes for the picture. cut: walls are drawn only up to this height, so that one can look in."""
    w, d = plan.size
    out = []

    def add(x0, y0, z0, x1, y1, z1, colour, kind=PLAIN):
        out.append([x0, y0, z0, x1, y1, z1, *colour, kind])

    t, high = .15, plan.height
    north, side, south = (cut, cut * .75, .18) if cut else (high, high, high)
    add(-t, d, 0, w + t, d + t, north, WALL)
    add(w, -t, 0, w + t, d, side, WALL)
    add(-t, -t, 0, w, 0, south, WALL)
    y0, y1 = (plan.door[0][1], plan.door[1][1]) if plan.door else (0, 0)
    add(-t, 0, 0, 0, y0, side, WALL)
    add(-t, y1, 0, 0, d, side, WALL)
    if not cut:
        add(-t, y0, 2.2, 0, y1, high, WALL)
        add(-.10, y0, 0, -.06, y1, 2.2, (.10, .16, .24))
    for b in plan.boxes:
        x0, y0, x1, y1 = b["at"]
        k = b["kind"]
        if k == "wall":
            add(x0, y0, 0, x1, y1, cut or b["height"], WALL)
        elif k == "partition":
            add(x0, y0, 0, x1, y1, b["height"], (.62, .47, .33))
        elif k == "till":
            add(x0, y0, 0, x1, y1, b["height"] - .06, (.55, .38, .24))
            add(x0 - .05, y0 - .05, b["height"] - .06, x1 + .05, y1 + .05, b["height"], (.86, .84, .78))
            add(x0 + .15, y1 - .75, b["height"], x0 + .6, y1 - .3, b["height"] + .32, (.13, .14, .17))
        else:
            add(x0, y0, 0, x1, y1, b["height"], (.72, .72, .70), {"shelf": SHELF, "fridge": FRIDGE, "clothes": CLOTHES}.get(k, PLAIN))
    for c in cameras:
        r = .13
        add(c.x - r, c.y - r, c.z - r, c.x + r, c.y + r, c.z + r, (1, 1, 1), LIT)
        add(c.x - .025, c.y - .025, 0, c.x + .025, c.y + .025, c.z, (.75, .78, .85))
    return np.array(out, float)


SKIN, HAIR, JACKET, JEANS = (.93, .70, .55), (.24, .14, .08), (.80, .13, .16), (.13, .17, .33)


def person(x: float, y: float, yaw: float, phase: float = 0.0, gaze: float | None = None, jacket=JACKET) -> list[list[float]]:
    """A walking person 1.75 m tall out of capsules. yaw and gaze (the head) in radians, phase of the step."""
    c, s = math.cos(yaw), math.sin(yaw)
    g = yaw if gaze is None else gaze
    cg, sg = math.cos(g), math.sin(g)
    out = []

    def cap(a, b, r, colour, head=False):
        k, m = (cg, sg) if head else (c, s)
        row = []
        for f, left, z in (a, b):
            row += [x + f * k - left * m, y + f * m + left * k, z]
        out.append([*row, r, *colour])

    swing = .30 * math.sin(phase)
    for side in (1, -1):
        q = swing * side
        knee = (q * .55 + .05, .10 * side, .50)
        foot = (q, .10 * side, .09 + .08 * max(0, math.cos(phase) * side) * (abs(swing) < .29))
        cap((0, .09 * side, .92), knee, .085, JEANS)
        cap(knee, foot, .066, JEANS)
        cap((foot[0] - .02, foot[1], .055), (foot[0] + .14, foot[1], .055), .055, (.92, .92, .92))
        elbow = (-q * .5 - .02, .27 * side, 1.12)
        hand = (-q * .9 + .12, .25 * side, .93)
        cap((0, .21 * side, 1.38), elbow, .062, jacket)
        cap(elbow, hand, .052, jacket)
        cap(hand, hand, .055, SKIN)
    cap((0, .10, 1.36), (0, -.10, 1.36), .115, jacket)
    cap((0, .05, 1.0), (0, .04, 1.36), .145, jacket)
    cap((0, -.05, 1.0), (0, -.04, 1.36), .145, jacket)
    cap((.145, 0, 1.02), (.12, 0, 1.40), .012, (.95, .85, .30))
    cap((0, 0, 1.45), (0, 0, 1.52), .055, SKIN)
    cap((.015, 0, 1.585), (0, 0, 1.655), .098, SKIN, True)
    cap((-.028, 0, 1.615), (-.018, 0, 1.690), .104, HAIR, True)
    cap((.030, .035, 1.735), (.030, -.035, 1.735), .045, HAIR, True)
    for side in (1, -1):
        cap((.094, .037 * side, 1.642), (.094, .037 * side, 1.642), .019, (.97, .97, .97), True)
        cap((.107, .037 * side, 1.642), (.107, .037 * side, 1.642), .0085, (.06, .05, .05), True)
        cap((.112, .055 * side, 1.680), (.118, .022 * side, 1.677), .007, HAIR, True)
        cap((0, .100 * side, 1.625), (0, .100 * side, 1.645), .018, SKIN, True)
    cap((.112, 0, 1.635), (.124, 0, 1.610), .013, (.86, .58, .46), True)
    cap((.106, .026, 1.570), (.106, -.026, 1.570), .008, (.62, .20, .20), True)
    return out


def capybara(x: float, y: float, z: float, yaw: float) -> list[list[float]]:
    c, s = math.cos(yaw), math.sin(yaw)
    fur, dark = (.60, .38, .20), (.20, .12, .08)
    parts = [((-.22, 0, .30), (.12, 0, .32), .17, fur), ((.16, 0, .46), (.38, 0, .44), .105, fur), ((.42, 0, .44), (.46, 0, .43), .075, dark)]
    for side in (1, -1):
        parts += [((-.22, .09 * side, .16), (-.22, .09 * side, .05), .05, fur), ((.12, .09 * side, .16), (.12, .09 * side, .05), .05, fur),
                  ((.17, .08 * side, .56), (.17, .08 * side, .58), .030, dark), ((.31, .092 * side, .49), (.31, .092 * side, .49), .018, (.03, .03, .03))]
    return [[x + a[0] * c - a[1] * s, y + a[0] * s + a[1] * c, z + a[2], x + b[0] * c - b[1] * s, y + b[0] * s + b[1] * c, z + b[2], r, *k] for a, b, r, k in parts]


def _groups(figures: Sequence[list[list[float]]]) -> tuple[np.ndarray, np.ndarray]:
    caps, groups = [], []
    for f in figures:
        a = np.array(f, float)
        ends = np.vstack([a[:, :3], a[:, 3:6]])
        m = (ends.min(0) + ends.max(0)) / 2
        groups.append([*m, np.linalg.norm(ends - m, axis=1).max() + a[:, 6].max(), len(caps), len(caps) + len(a)])
        caps += f
    return np.array(caps, float).reshape(-1, 10), np.array(groups, float).reshape(-1, 6)


def _show(linear: np.ndarray, gamma: float) -> np.ndarray:
    return (np.clip(linear, 0, 1) ** gamma * 255 + .5).astype(np.uint8)


def haze(plan: Plan, cameras: Sequence[Camera], width: int, height: int, view: np.ndarray, cut: float = 1.2) -> np.ndarray:
    """The light in the air above the floor, calculated for every fourth pixel and enlarged. Figures are left out."""
    from PIL import Image

    caps, groups = _groups([])
    q = 4
    fog = _haze(view, width // q, height // q, furniture(plan, cut, cameras), caps, groups, plan.solids(), rows(cameras), np.array([*plan.size, plan.height]))
    return np.stack([np.asarray(Image.fromarray(fog[..., k].astype(np.float32)).resize((width, height), Image.BICUBIC)) for k in range(3)], -1)


def night(plan: Plan, cameras: Sequence[Camera], figures=(), width: int = 1280, height: int = 720, view: np.ndarray | None = None, aa: int = 2, marks: Sequence[int] = (),
          cut: float = 1.2, window: tuple[int, int, int, int] | None = None, fog: np.ndarray | None = None) -> np.ndarray:
    """The shop from above. The light is the best class of all cameras for a face above that place on the floor.

    marks: class 0 to 5 for every figure, it is lit in this colour as a whole. window: x, y, width, height of a part
    of the picture, so that a film calculates only what moves. fog: result of haze() for the same cameras.
    """
    view = overview(plan, width / height) if view is None else view
    fog = haze(plan, cameras, width, height, view, cut) if fog is None else fog
    x, y, w, h = window or (0, 0, width, height)
    caps, groups = _groups(figures)
    size, private = np.array([*plan.size, plan.height]), np.array(plan.private, float).reshape(-1, 4)
    m = np.concatenate([np.full(len(f), marks[i] if i < len(marks) else -1.0) for i, f in enumerate(figures)] or [np.zeros(0)])
    im = _trace(view, width, height, (x, y, w, h), aa, furniture(plan, cut, cameras), caps, groups, plan.solids(), rows(cameras), np.zeros((0, 3)), True, plan.face, size, private, m)
    return _show(im + fog[y:y + h, x:x + w], .74)


def frame_of(spot, x: float, y: float, width: int, height: int, r: float = .85, top: float = 1.95) -> tuple[int, int, int, int] | None:
    """Part of the picture that a person at x, y can touch, as x, y, width, height. spot: gives the pixel of a point or None."""
    p = [spot((x + a, y + b, z)) for a in (-r, r) for b in (-r, r) for z in (0, top)]
    if any(q is None for q in p):
        return 0, 0, width, height
    x0, x1 = max(0, int(min(q[0] for q in p))), min(width, int(max(q[0] for q in p)) + 1)
    y0, y1 = max(0, int(min(q[1] for q in p))), min(height, int(max(q[1] for q in p)) + 1)
    return (x0, y0, x1 - x0, y1 - y0) if x1 > x0 and y1 > y0 else None


def overview(plan: Plan, aspect: float) -> np.ndarray:
    w, d = plan.size
    return look((w * .5, -d * .40, w * .94), (w * .5, d * .455, 0), 58, aspect)


def camera_picture(plan: Plan, camera: Camera, figures=(), width: int = 640, height: int = 360, window: tuple[int, int, int, int] | None = None, aa: int = 2) -> np.ndarray:
    """What this camera records, with the lamps on. window: x, y, width, height of a part of the picture."""
    caps, groups = _groups(figures)
    w, d = plan.size
    lamps = np.array([(x, y, plan.height - .05) for x in np.arange(1.5, w, 3.0) for y in np.arange(1.4, d, 2.75)])
    size = np.array([w, d, plan.height])
    im = _trace(of_camera(camera), width, height, window or (0, 0, width, height), aa, furniture(plan), caps, groups, plan.solids(), rows([]), lamps, False, plan.face, size, np.zeros((0, 4)), np.zeros(0))
    return _show(im, .72)
