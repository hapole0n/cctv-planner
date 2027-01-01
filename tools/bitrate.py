"""How many Mbit/s a drawn film of the shop needs: empty or with a person, with the lamps on and with the noise of a dark room.

python tools/bitrate.py      writes data/bitrate.csv. 1920 x 1080, 15 frames per second, 12 s, a key frame every 2 s, no B frames.
The encoder is x264 of ffmpeg with constant quality 25, not the encoder of the camera in the laboratory.
How strong the noise of a real camera in the dark is, nobody measured. The result depends on it, so three strengths are tried:
a standard deviation of 3, 4 and 5 of 255 levels. Cut to whole levels, as it is added here, that is 2.6, 3.6 and 4.6.
"""
from __future__ import annotations

import csv
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools/style")]
from films import step  # noqa: E402

from cctvplan.plan import Plan  # noqa: E402
from cctvplan.render import camera_picture, frame_of, person  # noqa: E402

FPS, SECONDS, W, H = 15, 12, 1920, 1080


def pictures(plan, camera, moving):
    base = camera_picture(plan, camera, width=W, height=H, aa=1)
    for i in range(FPS * SECONDS):
        f = base.copy()
        if moving:
            x, y, yaw = step(plan.walk, 1.0 + 1.2 * i / FPS)
            part = frame_of(lambda p: camera.project(*p), x, y, W, H)
            if part:
                x0, y0, w, h = part
                f[y0:y0 + h, x0:x0 + w] = camera_picture(plan, camera, [person(x, y, yaw, i * .55)], W, H, part, aa=1)
        yield f


def size(frames, noise):
    """Bytes of the coded film without the container."""
    rng = np.random.default_rng(1)
    grain = [np.repeat((rng.normal(0, noise, (H, W, 1))).astype(np.int16), 3, 2) for _ in range(7)] if noise else []
    with tempfile.TemporaryDirectory() as t:
        out = Path(t) / "a.264"
        p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "25", "-g", "30", "-bf", "0", "-pix_fmt", "yuv420p", "-f", "h264", str(out)], stdin=subprocess.PIPE)
        for i, f in enumerate(frames):
            if noise:
                k = grain[i % 7]
                f = np.clip(np.roll(k, (i * 37 % H, i * 91 % W), (0, 1)) + (f * .45).astype(np.int16) + 10, 0, 255).astype(np.uint8)
            p.stdin.write(f.tobytes())
        p.stdin.close()
        if p.wait():
            raise SystemExit("ffmpeg failed")
        return out.stat().st_size


def main():
    plan = Plan.load(ROOT / "plans/shop.yaml")
    camera = plan.cameras[1]
    rows = []
    for noise in (0, 3, 4, 5):
        for moving, scene in enumerate(("empty shop", "a person walks")):
            mbit = size(pictures(plan, camera, moving), noise) * 8 / SECONDS / 1e6
            rows.append({"scene": scene + (", dark" if noise else ", light on"), "noise": noise, "encoder": "x264", "mbit_per_s": round(mbit, 3), "gb_per_day": round(mbit / 8 * 86.4, 2)})
            print(rows[-1], flush=True)
    with open(ROOT / "data/bitrate.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
