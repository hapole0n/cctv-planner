"""What cameras see on a plan: density of pixels on a grid, exact outline of the free view, numbers for a layout."""
from __future__ import annotations

import math
from collections.abc import Iterator, Sequence

import numpy as np
from numba import njit, prange

from .camera import CLASSES, Camera
from .plan import Plan


@njit(cache=True, fastmath=True)
def blocked(ax, ay, az, bx, by, bz, solids):
    """Does a box stand between a and b? A line that only touches a side is free."""
    ax, ay, az = 1.0 * ax, 1.0 * ay, 1.0 * az
    dx, dy, dz = bx - ax, by - ay, bz - az
    for i in range(solids.shape[0]):
        t0, t1 = 1e-6, 1 - 1e-6
        for o, d, lo, hi in ((ax, dx, solids[i, 0], solids[i, 2]), (ay, dy, solids[i, 1], solids[i, 3]), (az, dz, -1.0, solids[i, 4])):
            if abs(d) < 1e-12:
                if o <= lo or o >= hi:
                    t0 = 2.0
                    break
                continue
            u, v = (lo - o) / d, (hi - o) / d
            if u > v:
                u, v = v, u
            t0, t1 = max(t0, u), min(t1, v)
            if t0 >= t1:
                break
        if t1 - t0 > 1e-9:
            return True
    return False


@njit(cache=True, fastmath=True)
def density_at(c, x, y, z, solids):
    """Pixels per metre of camera row c at a point, 0 when the point is outside the picture or hidden."""
    dx, dy, dz = x - c[0], y - c[1], z - c[2]
    depth = dx * c[3] + dy * c[4] + dz * c[5]
    if depth < 0.05:
        return 0.0
    if abs(dx * c[6] + dy * c[7] + dz * c[8]) > depth * c[12] or abs(dx * c[9] + dy * c[10] + dz * c[11]) > depth * c[13]:
        return 0.0
    if blocked(c[0], c[1], c[2], x, y, z, solids):
        return 0.0
    return c[14] / depth


@njit(cache=True, parallel=True)
def _density(cams, xs, ys, z, solids):
    out = np.zeros((cams.shape[0], xs.size), np.float32)
    for k in prange(cams.shape[0]):
        for i in range(xs.size):
            out[k, i] = density_at(cams[k], xs[i], ys[i], z, solids)
    return out


def rows(cameras: Sequence[Camera]) -> np.ndarray:
    return np.array([c.row() for c in cameras], float).reshape(-1, 15)


def density(plan: Plan, cameras: Sequence[Camera], xs, ys, z: float | None = None) -> np.ndarray:
    """Pixels per metre, one row per camera, one column per point."""
    xs, ys = np.ravel(xs).astype(float), np.ravel(ys).astype(float)
    return _density(rows(cameras), xs, ys, plan.face if z is None else z, plan.solids())


def coverage(plan: Plan, cameras: Sequence[Camera], step: float = 0.1) -> tuple[np.ndarray, np.ndarray]:
    """Best density per cell of the floor, and the mask of the cells that count."""
    gx, gy, free = plan.grid(step)
    best = np.zeros(gx.shape, np.float32)
    if len(cameras):
        best[free] = density(plan, cameras, gx[free], gy[free]).max(0)
    return best, free


def summary(plan: Plan, cameras: Sequence[Camera], step: float = 0.1) -> dict:
    """Areas in square metres and shares."""
    best, free = coverage(plan, cameras, step)
    gx, gy, _ = plan.grid(step)
    need, _ = plan.demand(gx, gy)
    cell = step * step
    out = {"floor_m2": free.sum() * cell, "blind_m2": (free & (best == 0)).sum() * cell, "enough_share": float((best >= need)[free].mean())}
    for name, limit in CLASSES:
        out[f"{name}_m2"] = (free & (best >= limit)).sum() * cell
    for z in plan.zones:
        x0, y0, x1, y1 = z["at"]
        m = free & (gx >= x0) & (gx <= x1) & (gy >= y0) & (gy <= y1)
        out[f"{z['name']}_share"] = float((best >= need)[m].mean())
    out["private_seen_m2"] = private_seen(plan, cameras, step)
    return {k: round(float(v), 4) for k, v in out.items()}


#: heights at which private places are checked, from the feet to the head, every 10 cm. A few heights are not enough:
#: the picture of a camera can begin or end between two of them
PERSON = tuple(k / 10 for k in range(1, 21))


def _private(plan: Plan, cameras: Sequence[Camera], step: float, heights: Sequence[float]) -> Iterator[np.ndarray]:
    """One table per private place: does this camera (row) see a part of a person at this point of the floor (column)?"""
    for x0, y0, x1, y1 in plan.private:
        gx, gy = np.meshgrid(np.arange(x0 + step / 2, x1, step), np.arange(y0 + step / 2, y1, step))
        seen = np.zeros((len(cameras), gx.size), bool)
        for z in heights:
            seen |= density(plan, cameras, gx, gy, z) > 0
        yield seen


def private_seen(plan: Plan, cameras: Sequence[Camera], step: float = 0.1, heights: Sequence[float] = PERSON) -> float:
    """Floor area of private places where a part of a person can be seen without a mask.

    A camera far away can have only the legs in its picture, one close by can look over a partition at a head.
    """
    return sum(int(seen.any(0).sum()) for seen in _private(plan, cameras, step, heights)) * step * step


def looks_inside(plan: Plan, cameras: Sequence[Camera], step: float = 0.1) -> np.ndarray:
    """For every camera on its own: does it see a part of a person in a private place?"""
    out = np.zeros(len(cameras), bool)
    for seen in _private(plan, cameras, step, PERSON):
        out |= seen.any(1)
    return out


def on_the_way(plan: Plan, cameras: Sequence[Camera], step: float = 0.05) -> dict[str, float]:
    """Metres of the walk of the plan, inside the room: all, those where no camera sees the face, and those of each class."""
    points = []
    for (x0, y0), (x1, y1) in zip(plan.walk, plan.walk[1:], strict=False):
        n = max(1, round(math.dist((x0, y0), (x1, y1)) / step))
        points += [(x0 + (x1 - x0) * (i + .5) / n, y0 + (y1 - y0) * (i + .5) / n, math.dist((x0, y0), (x1, y1)) / n) for i in range(n)]
    x, y, d = np.array([p for p in points if 0 < p[0] < plan.size[0] and 0 < p[1] < plan.size[1]]).T
    best = density(plan, cameras, x, y).max(0)
    out = {"length_m": d.sum(), "unseen_m": d[best == 0].sum()}
    for name, limit in CLASSES:
        out[f"{name}_m"] = d[best >= limit].sum()
    return {k: round(float(v), 2) for k, v in out.items()}


def outline(plan: Plan, x: float, y: float, start: float | None = None, width: float = 360.0) -> list[tuple[float, float]]:
    """Exact outline of the free view on the plan for things that reach the ceiling height of the camera or more.

    Rays go to every corner and just past it on both sides, so the edges of shadows are exact and not a matter of a grid.
    start, width: directions in degrees, from start to the left. Without start all around.
    """
    h = plan.lens.z
    rects = [b["at"] for b in plan.boxes if b["height"] >= h] + [[0, 0, *plan.size]]
    segs = []
    for x0, y0, x1, y1 in rects:
        segs += [(x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)]
    s = np.array(segs, float)
    full = start is None or width >= 360
    a0 = 0.0 if start is None else math.radians(start)
    span = 2 * math.pi if full else math.radians(width)
    angles = [] if full else [0.0, span]
    for cx, cy in s[:, :2]:
        a = (math.atan2(cy - y, cx - x) - a0) % (2 * math.pi)
        angles += [v % (2 * math.pi) for v in (a - 1e-7, a, a + 1e-7) if full or 0 <= v <= span]
    points = [] if full else [(x, y)]
    for a in sorted(angles):
        dx, dy = math.cos(a0 + a), math.sin(a0 + a)
        ex, ey = s[:, 2] - s[:, 0], s[:, 3] - s[:, 1]
        det = dx * ey - dy * ex
        with np.errstate(divide="ignore", invalid="ignore"):
            t = ((s[:, 0] - x) * ey - (s[:, 1] - y) * ex) / det
            u = ((s[:, 0] - x) * dy - (s[:, 1] - y) * dx) / det
        hit = (np.abs(det) > 1e-12) & (t > 1e-9) & (u >= -1e-9) & (u <= 1 + 1e-9)
        if hit.any():
            r = t[hit].min()
            points.append((x + r * dx, y + r * dy))
    return points


def area(points: Sequence[tuple[float, float]]) -> float:
    p = np.array(points)
    q = np.roll(p, -1, 0)
    return float(abs((p[:, 0] * q[:, 1] - q[:, 0] * p[:, 1]).sum()) / 2)
