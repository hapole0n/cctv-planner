"""Three functions of the camera from laboratory 1, as an own small version: movement, a line, a zone."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np

Point = tuple[float, float]


def side(a: Point, b: Point, p: Point) -> float:
    """Positive on the left of the line from a to b."""
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


@dataclass
class Line:
    """Reports a step over the piece from a to b. AB: from the left side to the right side, BA: back."""

    a: Point
    b: Point
    direction: str = "both"
    last: Point | None = None

    def step(self, p: Point) -> str | None:
        q, self.last = self.last, p
        if q is None:
            return None
        s0, s1 = side(self.a, self.b, q), side(self.a, self.b, p)
        if (s0 > 0) == (s1 > 0):
            return None
        if side(q, p, self.a) * side(q, p, self.b) > 0:
            return None         # walked past the end of the line
        way = "AB" if s0 > 0 else "BA"
        return way if self.direction in ("both", way) else None


def in_polygon(polygon: Sequence[Point], p: Point) -> bool:
    c, n = False, len(polygon)
    for i in range(n):
        (x0, y0), (x1, y1) = polygon[i], polygon[i - 1]
        if (y0 > p[1]) != (y1 > p[1]) and p[0] < (x1 - x0) * (p[1] - y0) / (y1 - y0) + x0:
            c = not c
    return c


@dataclass
class Zone:
    """Reports the moment in which somebody appears in the zone."""

    polygon: Sequence[Point]
    inside: bool = False

    def step(self, p: Point) -> bool:
        was, self.inside = self.inside, in_polygon(self.polygon, p)
        return self.inside and not was


@dataclass
class Motion:
    """Compares a grey picture with a slow average of the pictures before. sensitivity: 0 to 100, higher sees smaller changes.
    threshold: percent of the zone that has to change. quiet: a new alarm needs so many seconds without movement or after the last alarm."""

    zone: tuple[int, int, int, int]
    sensitivity: float = 25
    threshold: float = 47
    quiet: float = 5.0
    mean: np.ndarray | None = None
    since: float = -1e9
    level: float = 0.0
    alarms: list[float] = field(default_factory=list)

    def step(self, t: float, grey: np.ndarray) -> bool:
        x0, y0, x1, y1 = self.zone
        g = grey[y0:y1, x0:x1].astype(np.float32)
        if self.mean is None:
            self.mean = g.copy()
        limit = 2 + 0.6 * (100 - self.sensitivity)
        self.level = float((np.abs(g - self.mean) > limit).mean() * 100)
        self.mean += 0.05 * (g - self.mean)
        if self.level < self.threshold or t - self.since < self.quiet:
            return False
        self.since = t
        self.alarms.append(t)
        return True
