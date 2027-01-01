"""cctvplan check | search | draw | view | lens | disk | mask"""
from __future__ import annotations

import argparse
import math
from collections.abc import Sequence
from pathlib import Path

from .camera import CLASSES, Camera


def positive(text: str) -> float:
    v = float(text)
    if not 0 < v < math.inf:
        raise argparse.ArgumentTypeError("must be more than 0")
    return v


def whole(text: str) -> int:
    v = int(text)
    if v < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return v


def show(cameras: Sequence[Camera]) -> None:
    print(" nr      x      y  height  direction  tilt")
    for i, c in enumerate(cameras, 1):
        print(f"{i:3d} {c.x:6.2f} {c.y:6.2f} {c.z:7.2f} {c.yaw:10.0f} {c.tilt:5.0f}")


def numbers(plan, cameras) -> None:
    from .vision import summary

    s = summary(plan, cameras)
    print(f"floor {s['floor_m2']:.1f} m2, blind {s['blind_m2']:.1f} m2, good enough {100 * s['enough_share']:.1f} %")
    for z in plan.zones:
        print(f"  {z['name']}: {100 * s[z['name'] + '_share']:.1f} % good enough to {z['need']}")
    print(f"private places seen without a mask: {s['private_seen_m2']:.1f} m2")


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="cctvplan", description="Where to put cameras, what they see and how much disk they need.")
    sub = p.add_subparsers(dest="job", required=True)
    for name, text in (("check", "numbers for the cameras of a plan"), ("search", "better places"), ("draw", "plan as SVG"), ("view", "picture of one camera as PNG")):
        q = sub.add_parser(name, help=text)
        q.add_argument("plan", type=Path)
        if name in ("search", "draw"):
            q.add_argument("-n", type=whole, help="number of cameras to place anew")
        if name in ("draw", "view"):
            q.add_argument("-o", "--out", type=Path, default=Path("plan.svg" if name == "draw" else "view.png"))
        if name == "view":
            q.add_argument("-c", "--camera", type=whole, default=1)
            q.add_argument("--no-mask", action="store_true")
    q = sub.add_parser("lens", help="how far each class reaches")
    q.add_argument("--focal", type=positive, default=2.8)
    q.add_argument("--sensor", type=positive, nargs=2, default=(5.37, 3.02), metavar=("WIDTH", "HEIGHT"), help="millimetres")
    q.add_argument("--pixels", type=whole, nargs=2, default=(1920, 1080))
    q.add_argument("--height", type=float, default=2.7)
    q.add_argument("--tilt", type=float, default=20)
    q = sub.add_parser("disk", help="days of recording")
    q.add_argument("--gb", type=positive, default=1000)
    q.add_argument("--mbit", type=positive, default=4, help="per camera")
    q.add_argument("--cameras", type=whole, default=1)
    q.add_argument("--reserve", type=float, default=5, help="percent that stay free")
    q.add_argument("--hours", type=positive, default=24, help="hours recorded per day")
    q = sub.add_parser("mask", help="paint rectangles over parts of a photo")
    q.add_argument("photo", type=Path)
    q.add_argument("out", type=Path)
    q.add_argument("--box", type=float, nargs=4, action="append", required=True, metavar=("X0", "Y0", "X1", "Y1"), help="share of the width and height, 0 to 1")
    a = p.parse_args(argv)

    if a.job == "lens":
        c = Camera(z=a.height, tilt=a.tilt, focal=a.focal, sensor=tuple(a.sensor), pixels=tuple(a.pixels))
        print(f"angle of view {c.hfov:.1f} x {c.vfov:.1f} degrees")
        for name, limit in CLASSES:
            print(f"  {name:10s} {limit:6.1f} px/m  up to {c.reach(name):5.1f} m")
        print(f"a face at 1.6 m is in the picture from {c.blind_below(1.6):.2f} m, the floor from {c.blind_below(0):.2f} m")
    elif a.job == "disk":
        from .storage import hours_on

        h = hours_on(a.gb, a.mbit, a.cameras, a.reserve / 100)
        print(f"{h:.1f} hours of film, {h / a.hours:.1f} days with {a.hours:g} hours a day")
    elif a.job == "mask":
        from PIL import Image, ImageOps

        from .masks import paint

        try:
            im = ImageOps.exif_transpose(Image.open(a.photo)).convert("RGB")
        except OSError as e:
            p.error(str(e))
        w, h = im.size
        paint(im, [[(x0 * w, y0 * h), (x1 * w, y0 * h), (x1 * w, y1 * h), (x0 * w, y1 * h)] for x0, y0, x1, y1 in a.box]).save(a.out)
    else:
        from yaml import YAMLError

        from .plan import Plan

        try:
            plan = Plan.load(a.plan)
        except KeyError as e:
            p.error(f"{a.plan}: {e} is missing")
        except (OSError, ValueError, YAMLError) as e:
            p.error(str(e))
        cameras = plan.cameras
        if getattr(a, "n", None) or a.job == "search":
            from .search import Table, places

            n, free = a.n or len(cameras) or 1, places(plan)
            if not free:
                p.error("no place on the walls respects the private places")
            if n > len(free):
                p.error(f"only {len(free)} places on the walls respect the private places")
            table = Table.build(plan, free)
            cameras = [table.cameras[i] for i in table.search(n)]
        if a.job in ("check", "search"):
            show(cameras)
            numbers(plan, cameras)
        elif a.job == "draw":
            from .drawing import save

            print(save(plan, cameras, a.out))
        else:
            from PIL import Image

            from .masks import masks, paint
            from .render import camera_picture

            if not cameras:
                p.error("the plan has no cameras, write down the places that cctvplan search finds")
            if not 1 <= a.camera <= len(cameras):
                p.error(f"the plan has cameras 1 to {len(cameras)}")
            c = cameras[a.camera - 1]
            w, h = c.pixels[0] // 2, c.pixels[1] // 2
            im = Image.fromarray(camera_picture(plan, c, width=w, height=h))
            if not a.no_mask:
                im = paint(im, [[(x / 2, y / 2) for x, y in m] for m in masks(plan, c)], label="private")
            im.save(a.out)
            print(a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
