"""Bit rate, disk and network. Nothing here is measured: the rates come from the user or from data/bitrate.csv."""
from __future__ import annotations

from collections.abc import Sequence

GB = 1e9


def gigabytes(mbit: float, hours: float, cameras: int = 1) -> float:
    """Disk for a stream of so many Mbit/s, in GB of 10^9 bytes."""
    return mbit * 1e6 / 8 * hours * 3600 * cameras / GB


def hours_on(disk_gb: float, mbit: float, cameras: int = 1, reserve: float = 0.05) -> float:
    """How long a disk lasts before the oldest hour is overwritten. reserve: share that stays free."""
    return disk_gb * (1 - reserve) * GB * 8 / (mbit * 1e6 * cameras * 3600)


def recorded(events: Sequence[float], before: float = 30, after: float = 30, length: float = 0) -> list[tuple[float, float]]:
    """Pieces of film kept for alarms at these seconds. Pieces that touch are one piece, not two copies."""
    out: list[tuple[float, float]] = []
    for t in sorted(events):
        a, b = t - before, t + length + after
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def seconds(pieces: Sequence[tuple[float, float]]) -> float:
    return sum(b - a for a, b in pieces)


def load(mbit: float, cameras: int, viewers: int = 0, view_mbit: float | None = None, link: float = 100.0) -> dict:
    """Traffic at the recorder. viewers: screens that show all cameras at once, by default with the full stream."""
    into = mbit * cameras
    out = viewers * cameras * (mbit if view_mbit is None else view_mbit)
    return {"in_mbit": into, "out_mbit": out, "link_share": max(into, out) / link}
