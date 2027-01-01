"""Calculates every number of the README and writes results.json, the plans as SVG and the charts.

python tools/results.py
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools/style")]
from wykres import GOLD, NAVY, RED, TEAL, okno, plt  # noqa: E402

from cctvplan.camera import CLASSES  # noqa: E402
from cctvplan.drawing import save  # noqa: E402
from cctvplan.plan import Plan  # noqa: E402
from cctvplan.search import Table, improve, places  # noqa: E402
from cctvplan.storage import gigabytes, hours_on, load, recorded, seconds  # noqa: E402
from cctvplan.vision import on_the_way, private_seen, summary  # noqa: E402

ASSETS = ROOT / "docs/assets"
#: second check of the private places, on a grid of 1 cm at twenty heights from 0.1 to 2.0 m
FINE = [round(.1 * k, 1) for k in range(1, 21)]


def layout(cameras):
    return [[round(c.x, 2), round(c.y, 2), c.yaw, c.tilt] for c in cameras]


def alarms():
    out = {}
    with open(ROOT / "data/lab_alarms.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out.setdefault(r["list"], []).append(float(r["seconds"]))
    return out


def charts(best, guess, rates, lists):
    fig, (a, b) = plt.subplots(1, 2, figsize=(9.2, 3.5), gridspec_kw={"width_ratios": [1, 1.15]})
    n = [v["cameras"] for v in best]
    a.bar(n, [v["blind_m2"] for v in best], color=TEAL, width=.62)
    a.bar([3], [guess], color="none", edgecolor=RED, linewidth=1.6, width=.62)
    a.annotate(f"first guess {guess:.1f}", (3.3, guess), (3.55, guess + 12), color=RED, arrowprops={"arrowstyle": "-", "color": RED})
    for v in best:
        a.text(v["cameras"], v["blind_m2"] + 1.5, f"{v['blind_m2']:.1f}", ha="center", fontsize=9)
    a.set(title="Blind floor, places found by the program", xlabel="number of cameras", ylabel="m2 of 153 m2", ylim=(0, 1.13 * max(v["blind_m2"] for v in best)))
    a.grid(axis="x", visible=False)
    mbit = np.linspace(.5, 10, 200)
    for k, colour, y in ((1, NAVY, 3.5), (2, TEAL, 2.1), (4, "#9a6b00", .7)):
        b.plot(mbit, [hours_on(10, m, k) for m in mbit], color=colour)
        b.text(10.15, y, f"{k} camera" + "s" * (k > 1), color=colour, va="center", fontsize=9)
    for m, text, y in ((rates[1]["mbit_per_s"], "drawn film, light on", 21.5), (rates[-1]["mbit_per_s"], f"drawn film, dark, noise {rates[-1]['noise']}", 13.0)):
        b.plot([m], [hours_on(10, m)], "o", color=RED)
        b.annotate(f"{text}: {m:.1f} Mbit/s, {hours_on(10, m):.0f} h", (m, hours_on(10, m)), (m + .6, y), color=RED, va="center", arrowprops={"arrowstyle": "-", "color": RED})
    b.set(title="The 10 GB folder of laboratory 2, calculated", xlabel="Mbit/s per camera", ylabel="hours of film", xlim=(0, 12), ylim=(0, 26))
    okno(fig, ASSETS / "numbers.png", "numbers", "chart", status=["blind: places where no camera sees a face", "nobody measured the bit rate in class"])

    fig, axes = plt.subplots(2, 1, figsize=(9.2, 2.7), sharex=True)
    for ax, (name, t) in zip(axes, lists.items(), strict=True):
        for u, v in recorded(t):
            ax.axvspan(u, v, color=TEAL, alpha=.28, lw=0)
            ax.text(v + 2, .5, f"one film, {v - u:.0f} s", va="center", color=TEAL, fontsize=10)
        ax.vlines(t, .1, .9, color=RED, lw=2.2)
        for p, q in zip(t, t[1:], strict=False):
            ax.text((p + q) / 2, .5, f"{q - p:.0f}", ha="center", va="center", fontsize=9)
        ax.set(yticks=[], ylim=(0, 1), xlim=(-35, 175))
        ax.set_title(f"{len(t)} alarms, camera clock 03:2{'0:29' if name == 'A' else '9:30'}", fontsize=10)
        ax.grid(visible=False)
    axes[-1].set_xlabel("seconds after the first alarm")
    okno(fig, ASSETS / "timeline.png", "alarms measured in laboratory 1", "clock", status=["red: alarm, number: seconds between two", "green: film with 30 s before and 30 s after"])

    fig, ax = plt.subplots(figsize=(9.2, 3.5))
    v = [r["gb_per_day"] for r in rates]
    ax.barh(range(len(v)), v, .66, color=[NAVY if r["noise"] else GOLD for r in rates])
    for i, q in enumerate(v):
        ax.text(q + max(v) * .01, i, f"{q:.1f} GB", va="center")
    ax.set_yticks(range(len(v)), [r["scene"] + f", noise {r['noise']}" * (r["noise"] > 0) for r in rates])
    ax.invert_yaxis()
    ax.set(title="One camera, one day, 1920 x 1080, 15 frames per second", xlim=(0, max(v) * 1.12), xlabel="GB")
    ax.grid(axis="y", visible=False)
    okno(fig, ASSETS / "disk.png", "a day of recording", "disk", status=["measured with x264 on drawn films, not in the laboratory", "noise: standard deviation, of 255 levels"])


def main():
    plan = Plan.load(ROOT / "plans/shop.yaml")
    lens = plan.lens
    out = {"lens": {"hfov": round(lens.hfov, 1), "vfov": round(lens.vfov, 1), "reach_m": {n: round(lens.reach(n), 2) for n, _ in CLASSES},
                    "face_from_m": {str(t): round(lens.at(0, 0, 0, t).blind_below(plan.face), 2) for t in (15, 20, 25, 35)}}}
    out["first_guess"] = {"places": layout(plan.cameras), **summary(plan, plan.cameras), "walk": on_the_way(plan, plan.cameras)}
    out["third_camera_private_m2"] = round(private_seen(plan, plan.cameras[2:]), 4)
    table, steps = improve(plan)
    out["exchange"] = [{"places": layout([table.cameras[i] for i in s]), "score": round(table.score(s), 4), **summary(plan, [table.cameras[i] for i in s])} for s in steps]
    fourth = table.exchange([*steps[-1], table.greedy(4, steps[-1])[-1]])
    out["exchange_with_a_fourth"] = [{"places": layout([table.cameras[i] for i in s]), "score": round(table.score(s), 4), **summary(plan, [table.cameras[i] for i in s])} for s in fourth]
    free = Table.build(plan, places(plan))
    out["candidates"] = len(free.cameras)
    out["best"] = []
    for n in range(1, 7):
        s = free.search(n)
        c = [free.cameras[i] for i in s]
        out["best"].append({"cameras": n, "score": round(free.score(s), 4), "places": layout(c), **summary(plan, c), "private_seen_fine_m2": round(private_seen(plan, c, .01, FINE), 3), "walk": on_the_way(plan, c)})
        if n in (3, 4):
            save(plan, c, ROOT / f"docs/plans/shop-{n}-cameras.svg")
    save(plan, plan.cameras, ROOT / "docs/plans/shop-first-guess.svg")
    pair = free.best_pair()
    out["pair"] = {"all_pairs": round(free.score(pair), 6), "search": round(free.score(free.search(2)), 6), "tried": len(free.cameras) * (len(free.cameras) - 1) // 2}
    lists = alarms()
    out["laboratory"] = {k: {"alarms": len(t), "film_s": seconds(recorded(t)), "separate_films_s": 60 * len(t), "shortest_gap_s": min(b - a for a, b in zip(t, t[1:], strict=False))} for k, t in lists.items()}
    out["disk"] = {"folder_10GB_hours": {str(m): round(hours_on(10, m), 2) for m in (1, 2, 4, 8)}, "four_cameras_4mbit_30_days_gb": round(gigabytes(4, 24 * 30, 4)), "network_4x4_one_screen": load(4, 4, 1)}
    f = ROOT / "data/bitrate.csv"
    if f.exists():
        with open(f, encoding="utf-8") as h:
            out["bitrate"] = [{**r, "noise": int(r["noise"]), "mbit_per_s": float(r["mbit_per_s"]), "gb_per_day": float(r["gb_per_day"])} for r in csv.DictReader(h)]
        charts(out["best"], out["first_guess"]["blind_m2"], out["bitrate"], lists)
    (ROOT / "results.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
