import math

import numpy as np
import pytest

from cctvplan.camera import Camera
from cctvplan.vision import area, blocked, coverage, density, looks_inside, on_the_way, outline, private_seen, summary


def test_shadow_of_a_shelf_by_similar_triangles():
    # camera 2.7 m high, shelf 2.1 m high from 4 to 5 m, face at 1.5 m: the line over the far edge comes down
    # by 0.6 m on 5 m, so it reaches 1.5 m at 10 m
    shelf = np.array([[4.0, -1, 5, 1, 2.1]])
    assert blocked(0, 0, 2.7, 9.99, 0, 1.5, shelf)
    assert not blocked(0, 0, 2.7, 10.01, 0, 1.5, shelf)
    assert not blocked(0, 0, 2.7, 3.9, 0, 1.5, shelf)
    assert not blocked(0, 0, 2.7, 8, 0, 1.5, np.zeros((0, 5)))


def test_blocked_is_the_same_in_both_directions(shop):
    rng = np.random.default_rng(3)
    solids = shop.solids()
    for _ in range(500):
        a, b = rng.uniform((0, 0, 0), (18, 11, 3), (2, 3))
        assert blocked(*a, *b, solids) == blocked(*b, *a, solids)


def test_blocked_against_many_points_on_the_line(shop):
    rng = np.random.default_rng(4)
    solids = shop.solids()
    for _ in range(300):
        a, b = rng.uniform((0, 0, 0), (18, 11, 3), (2, 3))
        p = a + np.linspace(0, 1, 4001)[:, None] * (b - a)
        hit = any(((p[:, 0] > s[0]) & (p[:, 0] < s[2]) & (p[:, 1] > s[1]) & (p[:, 1] < s[3]) & (p[:, 2] < s[4])).any() for s in solids)
        assert blocked(*a, *b, solids) or not hit       # what the points find, the formula finds too


def test_outline_of_an_empty_room(hall):
    hall.boxes = hall.boxes[1:]                        # only the low box, the camera looks over it
    assert area(outline(hall, 2, 3)) == pytest.approx(60, rel=1e-4)
    quarter = outline(hall, 0.0, 0.0, 0, 90)
    assert area(quarter) == pytest.approx(60, rel=1e-4)


def test_outline_behind_a_wall():
    from cctvplan.plan import Plan

    p = Plan("t", (10, 6), 3, 1.6, [{"at": [4, 2, 5, 4], "height": 3, "kind": "wall"}], [], [], "observe", [], Camera(), [])
    # from (0, 3): the box covers a wedge with slopes -1/4 and 1/4. Free: room - box - shadow behind it
    # shadow from x=4 to 10 between the lines y = 3 +- x/4: integral of x/2 = (100 - 16) / 4 = 21, the box lies in it
    assert area(outline(p, 1e-9, 3)) == pytest.approx(60 - 21, abs=1e-3)


@pytest.mark.parametrize(("x", "y"), [(13.0, 1.0), (6.8, 10.18)])
def test_outline_and_grid_agree(shop, x, y):
    """Two different ways to the same area: rays to corners and a grid of points at the height of the camera.
    From the first place only the store room is hidden, from the second its wall throws a shadow into the shop too."""
    gx, gy = np.meshgrid(np.arange(.025, 18, .05), np.arange(.025, 11, .05))
    free = [not blocked(x, y, 2.7, a, b, 2.7, shop.solids()) for a, b in zip(gx.ravel(), gy.ravel(), strict=True)]
    grid = np.array(free).sum() * .05**2
    assert area(outline(shop, x, y)) == pytest.approx(grid, rel=.005)


def test_density_equals_camera(shop):
    c = shop.lens.at(1, 1, 30, 20)
    rng = np.random.default_rng(5)
    p = rng.uniform((0, 0), (18, 11), (400, 2))
    got = density(shop, [c], p[:, 0], p[:, 1])[0]
    want = [c.ppm(x, y, 1.6) if c.sees(x, y, 1.6) and not blocked(1, 1, 2.7, x, y, 1.6, shop.solids()) else 0 for x, y in p]
    assert got == pytest.approx(np.array(want), rel=1e-5)


def test_more_cameras_never_see_less(shop):
    a, free = coverage(shop, shop.cameras[:2], .25)
    b, _ = coverage(shop, shop.cameras, .25)
    assert (b >= a).all() and (b[~free] == 0).all()
    assert coverage(shop, [], .25)[0].max() == 0


def test_summary_adds_up(shop):
    s = summary(shop, shop.cameras)
    assert s["blind_m2"] + s["monitor_m2"] == pytest.approx(s["floor_m2"], abs=.02)
    assert s["identify_m2"] <= s["recognise_m2"] <= s["observe_m2"] <= s["detect_m2"]


def test_grid_step_does_not_decide(shop):
    a, b = (summary(shop, shop.cameras, v) for v in (.1, .05))
    assert a["blind_m2"] == pytest.approx(b["blind_m2"], rel=.04)


def test_first_guess_looks_into_the_fitting_rooms(shop):
    assert private_seen(shop, [shop.cameras[1]]) > 1
    assert private_seen(shop, []) == 0


def test_legs_and_heads_in_the_fitting_rooms_count(shop):
    """A check at 1.0 and 1.6 m alone lets both cameras pass."""
    legs = shop.lens.at(.05, 2.03, 0, 35)           # from the entrance: the upper edge of the picture is 0.9 m high at the rooms
    heads = shop.lens.at(17.95, 4.014, -180, 25)    # over the partition, which is 2.1 m high
    assert private_seen(shop, [legs]) > 1
    assert private_seen(shop, [heads]) > 0
    assert private_seen(shop, [legs, heads], heights=(1.0, 1.6)) == 0
    assert looks_inside(shop, [legs, heads, shop.lens.at(.05, .05, 60, 25)]).tolist() == [True, True, False]


def test_a_slice_between_two_heights_counts(shop):
    """Five heights are not enough either: this picture shows the far corner of the rooms only from 0.7 to 0.8 m."""
    c = shop.lens.at(.05, 6.491, 0, 35)
    assert private_seen(shop, [c], heights=(.1, .5, 1.0, 1.6, 2.0)) == 0
    assert private_seen(shop, [c]) > .1


def test_the_walk_never_goes_through_furniture(shop):
    for (x0, y0), (x1, y1) in zip(shop.walk, shop.walk[1:], strict=False):
        for t in np.linspace(0, 1, int(math.dist((x0, y0), (x1, y1)) / .05) + 2):
            x, y = x0 + t * (x1 - x0), y0 + t * (y1 - y0)
            for b in shop.boxes:
                r = b["at"]
                assert not (r[0] - .2 < x < r[2] + .2 and r[1] - .2 < y < r[3] + .2), (x, y, b)


def test_metres_on_the_way(hall):
    # a camera at (0, 3) looks along the x axis, the box from 4 to 5 m hides what lies behind it on the line y = 3
    hall.walk = [[-1, 3], [9, 3]]
    w = on_the_way(hall, [hall.lens.at(.01, 3, 0, 15)])
    assert w["length_m"] == pytest.approx(9, abs=.06)               # the metre outside does not count
    first = hall.lens.at(.01, 3, 0, 15).blind_below(1.6) + .01
    assert w["unseen_m"] == pytest.approx(first + 9 - 4, abs=.11)    # under the camera, in the box and behind it
    assert w["identify_m"] <= w["recognise_m"] <= w["observe_m"] == pytest.approx(9 - w["unseen_m"], abs=.06)
