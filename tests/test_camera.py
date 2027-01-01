"""Cases with a known answer."""
import math

import pytest

from cctvplan.camera import CLASSES, Camera, class_of


def test_angle_of_view():
    c = Camera(focal=5.0, sensor=(10.0, 5.0), pixels=(2000, 1000))
    assert c.hfov == pytest.approx(90)                                 # half of the sensor equals the focal length
    assert c.vfov == pytest.approx(2 * math.degrees(math.atan(.5)))


def test_density_is_width_of_picture_over_width_of_scene():
    c = Camera(z=1.6, focal=5.0, sensor=(10.0, 5.0), pixels=(2000, 1000))
    # 90 degrees: at 4 m the picture is 8 m wide, 2000 / 8
    assert c.ppm(4, 0, 1.6) == pytest.approx(250)
    assert c.ppm(4, 3, 1.6) == pytest.approx(250)                      # the same plane parallel to the sensor
    assert c.ppm(-1, 0, 1.6) == 0


def test_reach_and_class_agree():
    c = Camera()
    for name, limit in CLASSES:
        d = c.reach(name)
        assert c.scale / d == pytest.approx(limit)
        assert class_of(c.scale / (d - 1e-6)) == name
        assert class_of(c.scale / (d + 1e-6)) != name


@pytest.mark.parametrize(("ppm", "name"), [(12.4, None), (12.5, "monitor"), (24.9, "monitor"), (25, "detect"), (62.4, "detect"), (62.5, "observe"),
                                            (124.9, "observe"), (125, "recognise"), (249.9, "recognise"), (250, "identify"), (900, "identify")])
def test_limits(ppm, name):
    assert class_of(ppm) == name


def test_blind_area_under_the_camera():
    # lowest ray 45 degrees down: from 2.7 m a face at 1.7 m comes into the picture 1 m from the wall, the floor at 2.7 m
    c = Camera(z=2.7, focal=5.0, sensor=(10.0, 10.0), tilt=0)
    assert c.blind_below(1.7) == pytest.approx(1.0)
    assert c.blind_below(0) == pytest.approx(2.7)
    assert not c.sees(0.99, 0, 1.7)
    assert c.sees(1.01, 0, 1.7)
    assert c.at(0, 0, 0, 45).blind_below(0) == 0
    assert c.blind_below(2.8) == math.inf


def test_projection():
    c = Camera(x=1, y=2, z=3, yaw=30, tilt=20)
    f, r, u = c.axes()
    for a in (f, r, u):
        assert math.hypot(*a) == pytest.approx(1)
    p = [c.x + 5 * f[0], c.y + 5 * f[1], c.z + 5 * f[2]]
    assert c.project(*p) == pytest.approx((960, 540))
    q = [a + b for a, b in zip(p, r, strict=True)]
    assert c.project(*q)[0] - 960 == pytest.approx(c.ppm(*p))           # one metre to the right is ppm pixels
    assert c.project(*[a + b for a, b in zip(p, u, strict=True)])[1] < 540
    assert c.project(1 - f[0], 2 - f[1], 3 - f[2]) is None
