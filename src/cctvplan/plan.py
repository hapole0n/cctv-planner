"""A floor plan from a YAML file."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import yaml

from .camera import NEED, Camera

Rect = tuple[float, float, float, float]


def inside(r, x, y):
    """Works for numbers and for arrays."""
    return (x >= r[0]) & (x <= r[2]) & (y >= r[1]) & (y <= r[3])


@dataclass
class Plan:
    name: str
    size: tuple[float, float]
    height: float
    face: float
    boxes: list[dict]
    closed: list[Rect]
    private: list[Rect]
    default: str
    zones: list[dict]
    lens: Camera
    cameras: list[Camera]
    door: list[list[float]] = field(default_factory=list)
    walk: list[list[float]] = field(default_factory=list)

    @classmethod
    def load(cls, path: str | Path) -> Plan:
        d = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        c = d["camera"]
        lens = Camera(z=c["height"], focal=c["focal"], sensor=tuple(c["sensor"]), pixels=tuple(c["pixels"]))
        for z in d.get("zones", []):
            if z["need"] not in NEED:
                raise ValueError(f"zone {z['name']}: need must be one of {', '.join(NEED)}")
        for b in d.setdefault("boxes", []):
            x0, y0, x1, y1 = b["at"]
            if x0 >= x1 or y0 >= y1:
                raise ValueError(f"box {b['at']}: write the lower left corner first")
            b.setdefault("kind", "box")
        return cls(d.get("name", "room"), tuple(d["size"]), d["height"], d.get("face", 1.6), d["boxes"], d.get("closed", []), d.get("private", []),
                   d.get("default", "observe"), d.get("zones", []), lens, [lens.at(*v) for v in d.get("cameras", [])], d.get("door", []), d.get("walk", []))

    def solids(self) -> np.ndarray:
        """Boxes as rows x0, y0, x1, y1, height."""
        return np.array([[*b["at"], b["height"]] for b in self.boxes], float).reshape(-1, 5)

    def grid(self, step: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Centres of the cells of the floor and a mask of those where a person can stand and is meant to be seen."""
        xs = np.arange(step / 2, self.size[0], step)
        ys = np.arange(step / 2, self.size[1], step)
        gx, gy = np.meshgrid(xs, ys)
        free = np.ones(gx.shape, bool)
        for r in [b["at"] for b in self.boxes] + self.closed + self.private:
            free &= ~inside(r, gx, gy)
        return gx, gy, free

    def demand(self, gx: np.ndarray, gy: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Pixels per metre that every cell needs, and its weight in the search."""
        need, weight = np.full(gx.shape, NEED[self.default]), np.ones(gx.shape)
        for z in self.zones:
            m = inside(z["at"], gx, gy)
            need[m], weight[m] = NEED[z["need"]], z.get("weight", 1)
        return need, weight
