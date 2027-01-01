"""A camera as a pinhole: sensor, lens, position. How many pixels a metre gets, and what that is good for.

The classes are those of EN 62676-4, edition of 2015, quoted from memory: compare them with the edition in force before a real project.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

#: name, pixels per metre from which it holds
CLASSES = (("monitor", 12.5), ("detect", 25.0), ("observe", 62.5), ("recognise", 125.0), ("identify", 250.0))
NEED = dict(CLASSES)


def class_of(ppm: float) -> str | None:
    """The best class that this density reaches, None when it is below all of them."""
    best = None
    for name, limit in CLASSES:
        if ppm >= limit:
            best = name
    return best


@dataclass(frozen=True)
class Camera:
    """x, y, z in metres, yaw from the x axis to the left and tilt downwards in degrees, focal length and sensor in millimetres."""

    x: float = 0.0
    y: float = 0.0
    z: float = 2.7
    yaw: float = 0.0
    tilt: float = 0.0
    focal: float = 2.8
    sensor: tuple[float, float] = (5.37, 3.02)
    pixels: tuple[int, int] = (1920, 1080)

    @property
    def hfov(self) -> float:
        return math.degrees(2 * math.atan(self.sensor[0] / 2 / self.focal))

    @property
    def vfov(self) -> float:
        return math.degrees(2 * math.atan(self.sensor[1] / 2 / self.focal))

    @property
    def scale(self) -> float:
        """Focal length in pixels: a metre at a depth of one metre."""
        return self.pixels[0] * self.focal / self.sensor[0]

    def axes(self) -> tuple[tuple[float, float, float], ...]:
        """Unit vectors forward, right, up."""
        a, t = math.radians(self.yaw), math.radians(self.tilt)
        ca, sa, ct, st = math.cos(a), math.sin(a), math.cos(t), math.sin(t)
        return (ca * ct, sa * ct, -st), (sa, -ca, 0.0), (ca * st, sa * st, ct)

    def local(self, x: float, y: float, z: float) -> tuple[float, float, float]:
        """Depth along the axis, distance to the right, distance up."""
        d = (x - self.x, y - self.y, z - self.z)
        return tuple(sum(a * b for a, b in zip(d, v, strict=True)) for v in self.axes())  # type: ignore[return-value]

    def project(self, x: float, y: float, z: float) -> tuple[float, float] | None:
        """Pixel of a point, None when it lies behind the camera. The result can lie outside the picture."""
        depth, right, up = self.local(x, y, z)
        if depth <= 0:
            return None
        down = self.pixels[1] * self.focal / self.sensor[1]
        return self.pixels[0] / 2 + right * self.scale / depth, self.pixels[1] / 2 - up * down / depth

    def sees(self, x: float, y: float, z: float) -> bool:
        """Inside the picture. Walls and shelves are not asked here, see vision.py."""
        p = self.project(x, y, z)
        return p is not None and 0 <= p[0] <= self.pixels[0] and 0 <= p[1] <= self.pixels[1]

    def ppm(self, x: float, y: float, z: float) -> float:
        """Pixels per metre on a plane parallel to the sensor through this point."""
        depth = self.local(x, y, z)[0]
        return self.scale / depth if depth > 0 else 0.0

    def reach(self, name: str) -> float:
        """Greatest depth in metres at which a class still holds."""
        return self.scale / NEED[name]

    def blind_below(self, height: float) -> float:
        """Distance on the floor from the wall to the first place where something at this height is in the picture."""
        lowest = self.tilt + self.vfov / 2
        if height >= self.z or lowest <= 0:
            return math.inf
        return 0.0 if lowest >= 90 else (self.z - height) / math.tan(math.radians(lowest))

    def at(self, x: float, y: float, yaw: float, tilt: float) -> Camera:
        return replace(self, x=x, y=y, yaw=yaw, tilt=tilt)

    def row(self) -> list[float]:
        """Numbers for the compiled functions of vision.py."""
        f, r, u = self.axes()
        return [self.x, self.y, self.z, *f, *r, *u, self.sensor[0] / 2 / self.focal, self.sensor[1] / 2 / self.focal, self.scale]
