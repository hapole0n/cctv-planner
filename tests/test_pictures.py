import json
import math

import numpy as np
import pytest
from PIL import Image

from cctvplan.camera import Camera
from cctvplan.cli import main
from cctvplan.drawing import svg
from cctvplan.masks import clip, hull, mask_of, masks, paint
from cctvplan.render import camera_picture, person
from cctvplan.vision import area

from .conftest import ROOT


def test_hull_and_clip():
    assert sorted(hull([(0, 0), (2, 0), (2, 2), (0, 2), (1, 1)])) == [(0, 0), (0, 2), (2, 0), (2, 2)]
    assert area(clip([(-1, -1), (3, -1), (3, 3), (-1, 3)], (0, 0, 2, 2))) == pytest.approx(4)
    assert clip([(5, 5), (6, 5), (6, 6)], (0, 0, 2, 2)) == []


def test_mask_covers_every_point_of_the_room():
    rng = np.random.default_rng(2)
    r, h = (6.0, 1.0, 8.0, 2.5), 2.1
    for c in (Camera(yaw=10, tilt=15), Camera(x=7, y=2, z=2.7, yaw=30, tilt=30), Camera(x=5.9, y=4, yaw=-60, tilt=25)):
        m = mask_of(c, r, h)
        im = Image.new("L", c.pixels)
        from PIL import ImageDraw

        ImageDraw.Draw(im).polygon([tuple(v) for v in m], fill=255)
        a = np.asarray(im)
        n = 0
        for p in rng.uniform((r[0], r[1], 0), (r[2], r[3], h), (3000, 3)):
            if c.sees(*p) and c.local(*p)[0] > .1:
                u, v = c.project(*p)
                assert a[min(int(v), 1079), min(int(u), 1919)] == 255
                n += 1
        assert n > 20


def test_room_behind_the_camera_needs_no_mask():
    assert mask_of(Camera(yaw=180), (6, 1, 8, 2), 2.1) == []


def test_masks_of_the_first_guess(shop):
    assert len(masks(shop, shop.cameras[1])) == 2
    im = paint(Image.new("RGB", (100, 100), "white"), [[(10, 10), (50, 10), (50, 50), (10, 50)]])
    assert im.getpixel((30, 30)) == (0, 0, 128) and im.getpixel((70, 70)) == (255, 255, 255)


def test_picture_agrees_with_the_projection(shop):
    """The ray tracer and the formula put the head on the same pixel."""
    c = shop.cameras[1]
    x, y = 3.0, 1.9
    empty = camera_picture(shop, c, width=480, height=270, aa=1).astype(int)
    full = camera_picture(shop, c, [person(x, y, math.pi)], width=480, height=270, aa=1).astype(int)
    rows_, cols = np.nonzero(np.abs(full - empty).sum(-1) > 30)
    u, v = c.project(x, y, 1.78)
    assert rows_.min() == pytest.approx(v / 4, abs=3)
    body = [c.project(x, y, z)[0] / 4 for z in (.9, 1.7)]
    assert cols.min() < min(body) and cols.max() > max(body)
    window = camera_picture(shop, c, width=480, height=270, window=(100, 50, 60, 40), aa=1)
    assert np.abs(window.astype(int) - empty[50:90, 100:160]).max() <= 1


def test_people_in_the_fitting_rooms_change_no_pixel(shop):
    """The ray tracer is asked instead of the formula: 30 people stand in the rooms, and the pictures of the places from the search stay the same."""
    crowd = [person(x, y, math.pi) for x in np.arange(15.85, 17.9, .5) for y in (.25, .65, 1.05, 1.65, 2.0, 2.35)]

    def changed(c):
        a, b = (camera_picture(shop, c, who, 960, 540, aa=1).astype(int) for who in ([], crowd))
        return int((np.abs(a - b).sum(-1) > 0).sum())

    assert changed(shop.lens.at(.05, 2.03, 0, 35)) > 100        # this place passed when only 1.0 and 1.6 m were checked
    best = json.loads((ROOT / "results.json").read_text(encoding="utf-8"))["best"]
    assert [changed(shop.lens.at(*v)) for v in best[3]["places"]] == [0, 0, 0, 0]


def test_svg_and_command_line(shop, tmp_path, capsys):
    import xml.etree.ElementTree as ET

    ET.fromstring(svg(shop, shop.cameras, .25))
    plan = str(ROOT / "plans/shop.yaml")
    assert main(["check", plan]) == 0
    assert main(["lens", "--focal", "4"]) == 0
    assert main(["disk", "--gb", "10", "--mbit", "4"]) == 0
    assert "5.3 hours" in capsys.readouterr().out
    assert main(["draw", plan, "-o", str(tmp_path / "a.svg")]) == 0
    Image.new("RGB", (200, 100), "white").save(tmp_path / "a.png")
    assert main(["mask", str(tmp_path / "a.png"), str(tmp_path / "b.png"), "--box", ".5", "0", "1", "1"]) == 0
    b = Image.open(tmp_path / "b.png")
    assert b.getpixel((150, 50)) == (0, 0, 128) and b.getpixel((50, 50)) == (255, 255, 255)


def test_a_small_plan_without_extras(tmp_path, capsys):
    """Only what a plan must have: size, height, camera. One box without a kind, one camera."""
    f = tmp_path / "room.yaml"
    f.write_text("size: [5, 4]\nheight: 2.8\nboxes: [{at: [2, 1, 3, 2], height: 0.8}]\n"
                 "camera: {focal: 2.8, sensor: [5.37, 3.02], pixels: [1920, 1080], height: 2.5}\ncameras: [[0.05, 0.05, 45, 25]]\n")
    assert main(["check", str(f)]) == 0
    assert "floor 19.0 m2" in capsys.readouterr().out
    assert main(["draw", str(f), "-n", "1", "-o", str(tmp_path / "room.svg")]) == 0
    assert main(["view", str(f), "-o", str(tmp_path / "room.png")]) == 0
    assert Image.open(tmp_path / "room.png").size == (960, 540)


@pytest.mark.parametrize(("command", "text"), [
    (["search", "{plan}", "-n", "2"], "no place on the walls respects the private places"),
    (["search", "{plan}", "-n", "0"], "must be 1 or more"),
    (["check", "{none}"], "No such file"),
    (["mask", "{none}", "{none}", "--box", "0", "0", "1", "1"], "No such file"),
    (["check", "{half}"], "'size' is missing"),
    (["disk", "--mbit", "0"], "must be more than 0"),
    (["lens", "--focal", "-2"], "must be more than 0")])
def test_mistakes_get_one_sentence(command, text, tmp_path, capsys):
    camera = "camera: {focal: 2.8, sensor: [5.37, 3.02], pixels: [1920, 1080], height: 2.5}\n"
    (tmp_path / "plan.yaml").write_text("size: [5, 4]\nheight: 2.8\nprivate: [[0, 0, 5, 4]]\n" + camera)
    (tmp_path / "half.yaml").write_text(camera)
    names = {k: str(tmp_path / f"{k}.yaml") for k in ("plan", "half", "none")}
    with pytest.raises(SystemExit) as stop:
        main([c.format(**names) for c in command])
    assert stop.value.code == 2 and text in capsys.readouterr().err


def test_wrong_plans_are_named(tmp_path):
    from cctvplan.plan import Plan

    head = "size: [5, 4]\nheight: 2.8\ncamera: {focal: 2.8, sensor: [5.37, 3.02], pixels: [1920, 1080], height: 2.5}\n"
    f = tmp_path / "room.yaml"
    f.write_text(head + "boxes: [{at: [3, 1, 2, 2], height: 0.8}]\n")
    with pytest.raises(ValueError, match="lower left corner"):
        Plan.load(f)
    f.write_text(head + "zones: [{name: door, at: [0, 0, 1, 1], need: nice}]\n")
    with pytest.raises(ValueError, match="need must be one of"):
        Plan.load(f)
