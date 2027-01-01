"""Best places for N cameras: every place on the walls is tried, first one after another, then by exchange."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numba import njit, prange

from .camera import Camera
from .plan import Plan
from .vision import density, looks_inside, private_seen


def places(plan: Plan, step: float = 0.5, headings=(-60, -45, -30, -15, 0, 15, 30, 45, 60), tilts=(15, 25, 35)) -> list[Camera]:
    """Cameras on the outer walls and on inner walls of full height, that do not look into a private place."""
    w, d = plan.size
    walls = [((0, 0), (w, 0), 90), ((0, d), (w, d), -90), ((0, 0), (0, d), 0), ((w, 0), (w, d), 180)]
    for b in plan.boxes:
        if b["height"] >= plan.lens.z:
            x0, y0, x1, y1 = b["at"]
            walls += [((x0, y0), (x1, y0), -90), ((x0, y1), (x1, y1), 90), ((x0, y0), (x0, y1), 180), ((x1, y0), (x1, y1), 0)]
    hidden = [b["at"] for b in plan.boxes if b["height"] >= plan.lens.z] + plan.closed + plan.private
    out = []
    for (ax, ay), (bx, by), normal in walls:
        length = abs(bx - ax) + abs(by - ay)
        if length < step:
            continue
        nx, ny = round(np.cos(np.radians(normal))), round(np.sin(np.radians(normal)))
        for s in np.linspace(0.05, length - 0.05, max(2, round(length / step) + 1)):
            x = ax + (bx - ax) * s / length + 0.05 * nx
            y = ay + (by - ay) * s / length + 0.05 * ny
            if not (0 < x < w and 0 < y < d) or any(r[0] <= x <= r[2] and r[1] <= y <= r[3] for r in hidden):
                continue
            out += [plan.lens.at(round(float(x), 3), round(float(y), 3), (normal + h + 180) % 360 - 180, t) for h in headings for t in tilts]
    out = list(dict.fromkeys(out))          # a corner belongs to two walls and comes twice
    for grid in (0.1, 0.05):                # the coarse grid throws out most of them, the fine one looks at the rest
        out = [c for c, bad in zip(out, looks_inside(plan, out, grid), strict=True) if not bad]
    return out


@njit(cache=True, parallel=True)
def _gains(values, weight, have):
    out = np.zeros(values.shape[0])
    for k in prange(values.shape[0]):
        s = 0
        for i in range(values.shape[1]):
            v = values[k, i]
            s += weight[i] * (v if v > have[i] else have[i])
        out[k] = s
    return out


@njit(cache=True, parallel=True)
def _best_pair(values, weight):
    n = values.shape[0]
    best, who = np.zeros(n), np.zeros(n, np.int64)
    for a in prange(n):
        for b in range(a + 1, n):
            s = 0
            for i in range(values.shape[1]):
                s += weight[i] * max(values[a, i], values[b, i])
            if s > best[a]:
                best[a], who[a] = s, b
    a = int(np.argmax(best))
    return a, who[a], best[a]


@dataclass
class Table:
    """Points of every candidate on every cell: 2 when the need is met, 1 when a face is seen at all (12.5 px/m), 0 otherwise."""

    cameras: list[Camera]
    values: np.ndarray
    weight: np.ndarray

    @classmethod
    def build(cls, plan: Plan, cameras: Sequence[Camera], step: float = 0.25) -> Table:
        gx, gy, free = plan.grid(step)
        need, weight = plan.demand(gx, gy)
        d = density(plan, cameras, gx[free], gy[free])
        return cls(list(cameras), ((d >= 12.5).astype(np.int32) + (d >= need[free])), weight[free].astype(np.int32))

    @property
    def top(self) -> float:
        return 2.0 * float(self.weight.sum())

    def score(self, chosen: Sequence[int]) -> float:
        """Share of the points that are possible, 0 to 1."""
        if not len(chosen):
            return 0.0
        return float((self.values[list(chosen)].max(0) * self.weight).sum()) / self.top

    def have(self, chosen: Sequence[int]) -> np.ndarray:
        return self.values[list(chosen)].max(0) if len(chosen) else np.zeros(self.values.shape[1], np.int32)

    def greedy(self, n: int, start: Sequence[int] = ()) -> list[int]:
        chosen = list(start)
        while len(chosen) < n:
            chosen.append(int(np.argmax(_gains(self.values, self.weight, self.have(chosen)))))
        return chosen

    def exchange(self, chosen: Sequence[int], movable: int | None = None) -> list[list[int]]:
        """Moves one camera at a time to the place where it helps most, until no single move helps. All steps are returned."""
        steps = [list(chosen)]
        while True:
            now, best = self.score(steps[-1]), None
            for k in range(len(chosen)):
                rest = [c for i, c in enumerate(steps[-1]) if i != k]
                g = _gains(self.values, self.weight, self.have(rest)) / self.top
                j = int(np.argmax(g))
                if g[j] > now + 1e-9 and (best is None or g[j] > best[0]):
                    best = (g[j], k, j)
            if best is None:
                return steps
            new = list(steps[-1])
            new[best[1]] = best[2]
            steps.append(new)

    def search(self, n: int, tries: int = 30, seed: int = 1) -> list[int]:
        """The best result of the greedy start and of random starts, each improved by exchange.

        From left to right on the plan, so that a camera has the same number in the list, on the plan and in the films.
        """
        rng = np.random.default_rng(seed)
        starts = [self.greedy(n)] + [list(rng.choice(len(self.cameras), n, replace=False)) for _ in range(tries)]
        best = max((self.exchange(s)[-1] for s in starts), key=self.score)
        return sorted(best, key=lambda i: (self.cameras[i].x, self.cameras[i].y, self.cameras[i].yaw))

    def best_pair(self) -> list[int]:
        """The proven optimum for two cameras: all pairs are tried."""
        a, b, _ = _best_pair(self.values, self.weight)
        return [int(a), int(b)]


def improve(plan: Plan, step: float = 0.25) -> tuple[Table, list[list[int]]]:
    """Starts with the cameras of the plan and moves them one at a time.

    A camera that looks into a private place counts for nothing, so it has to move. Returns the table and the steps.
    """
    free = places(plan)
    table = Table.build(plan, free + plan.cameras, step)
    for i, c in enumerate(plan.cameras):
        if private_seen(plan, [c]) > 0:
            table.values[len(free) + i] = 0
    start = [len(free) + i for i in range(len(plan.cameras))]
    return table, table.exchange(start)
