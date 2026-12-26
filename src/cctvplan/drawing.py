"""The plan with its cameras as one SVG file."""
from __future__ import annotations

from collections.abc import Sequence
from html import escape
from pathlib import Path

import numpy as np

from .camera import CLASSES, Camera
from .plan import Plan
from .vision import coverage, summary

COLOURS = {"monitor": "#3b2a66", "detect": "#5b3fb0", "observe": "#2f6fe0", "recognise": "#f2b233", "identify": "#3ee08a"}


def svg(plan: Plan, cameras: Sequence[Camera], step: float = 0.1, scale: float = 60) -> str:
    """The floor in the colour of its best class, dark where no face is seen."""
    w, d = plan.size
    m, foot = 0.4, 0.9
    best, free = coverage(plan, cameras, step)
    level = np.where(free, np.searchsorted([c[1] for c in CLASSES], best, side="right"), -1)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{-m} {-m} {w + 2 * m} {d + 2 * m + foot}" width="{(w + 2 * m) * scale:.0f}" font-family="sans-serif">',
           f'<title>{escape(plan.name)}: what {len(cameras)} cameras see</title>', f'<rect x="{-m}" y="{-m}" width="{w + 2 * m}" height="{d + 2 * m + foot}" fill="#0b0f1e"/>', '<g shape-rendering="crispEdges">']
    for j, line in enumerate(level):
        start = 0
        for i in range(1, len(line) + 1):
            if i == len(line) or line[i] != line[start]:
                if line[start] >= 0:
                    colour = COLOURS[CLASSES[line[start] - 1][0]] if line[start] else "#1b2136"
                    out.append(f'<rect x="{start * step:.2f}" y="{d - (j + 1) * step:.2f}" width="{(i - start) * step:.2f}" height="{step:.2f}" fill="{colour}"/>')
                start = i
    out.append("</g>")
    for x0, y0, x1, y1 in plan.private:
        out.append(f'<rect x="{x0}" y="{d - y1:.2f}" width="{x1 - x0:.2f}" height="{y1 - y0:.2f}" fill="#7d1730"/>')
        out.append(f'<text x="{(x0 + x1) / 2:.2f}" y="{d - (y0 + y1) / 2 + .1:.2f}" font-size=".32" fill="#fff" text-anchor="middle">private</text>')
    for b in plan.boxes:
        x0, y0, x1, y1 = b["at"]
        out.append(f'<rect x="{x0}" y="{d - y1:.2f}" width="{x1 - x0:.2f}" height="{y1 - y0:.2f}" fill="#d9dce6" stroke="#0b0f1e" stroke-width=".03"/>')
    out.append(f'<rect x="0" y="0" width="{w}" height="{d}" fill="none" stroke="#d9dce6" stroke-width=".12"/>')
    if plan.door:
        (x0, y0), (x1, y1) = plan.door
        out.append(f'<line x1="{x0}" y1="{d - y0}" x2="{x1}" y2="{d - y1}" stroke="#0b0f1e" stroke-width=".16"/>')
    for i, c in enumerate(cameras, 1):
        a = np.radians(c.yaw)
        x, y = c.x + .35 * np.cos(a), d - c.y - .35 * np.sin(a)
        out.append(f'<line x1="{c.x:.2f}" y1="{d - c.y:.2f}" x2="{c.x + .9 * np.cos(a):.2f}" y2="{d - c.y - .9 * np.sin(a):.2f}" stroke="#fff" stroke-width=".07"/>')
        out.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r=".3" fill="#fff"/><text x="{x:.2f}" y="{y + .13:.2f}" font-size=".38" font-weight="bold" text-anchor="middle">{i}</text>')
    x = 0.0
    for name, limit in CLASSES[1:]:
        out.append(f'<rect x="{x:.2f}" y="{d + .45}" width=".35" height=".35" fill="{COLOURS[name]}"/><text x="{x + .45:.2f}" y="{d + .75}" font-size=".34" fill="#fff">{name}, {limit:g} px/m</text>')
        x += 3.35
    s = summary(plan, cameras, step)
    out.append(f'<text x="{w}" y="{d + .75}" font-size=".34" fill="#fff" text-anchor="end">blind: {s["blind_m2"]:.1f} m2</text></svg>')
    return "\n".join(out)


def save(plan: Plan, cameras: Sequence[Camera], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(svg(plan, cameras) + "\n", encoding="utf-8", newline="\n")
    return path
