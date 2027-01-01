import numpy as np

from cctvplan.analytics import Line, Motion, Zone, in_polygon


def walk(rule, points):
    return [r for r in (rule.step(p) for p in points) if r]


def test_line_in_both_directions():
    line = Line((0, 0), (0, 10))                      # left of this line is x < 0
    assert walk(line, [(-2, 5), (-1, 5), (1, 5), (2, 5), (-1, 5)]) == ["AB", "BA"]


def test_line_in_one_direction_like_the_list_in_the_camera():
    way = [(-1, 5), (1, 5), (-1, 5), (1, 5)]
    assert walk(Line((0, 0), (0, 10), "AB"), way) == ["AB", "AB"]
    assert walk(Line((0, 0), (0, 10), "BA"), way) == ["BA"]


def test_walking_past_the_end_of_the_line_is_no_event():
    assert walk(Line((0, 0), (0, 10)), [(-1, 11), (1, 11)]) == []


def test_zone_reports_only_the_appearance():
    z = Zone([(0, 0), (4, 0), (4, 4), (0, 4)])
    assert [z.step(p) for p in [(-1, 1), (1, 1), (2, 2), (5, 5), (1, 1)]] == [False, True, False, False, True]


def test_polygon_with_a_corner_inwards():
    p = [(0, 0), (4, 0), (4, 4), (2, 1), (0, 4)]
    assert in_polygon(p, (1, 1)) and in_polygon(p, (3.5, 2)) and not in_polygon(p, (2, 3))


def test_motion_threshold_and_quiet_time():
    rng = np.random.default_rng(1)
    m = Motion((0, 0, 40, 40), sensitivity=50, threshold=20, quiet=5)
    for i in range(100):                              # noise alone is no alarm
        assert not m.step(i / 10, 100 + rng.normal(0, 4, (40, 40)))
    got = []
    for i in range(200):                              # a bright thing that jumps for 20 s
        f = np.full((40, 40), 100.0)
        f[:, 0 if i % 2 else 20:][:, :20] = 220
        if m.step(10 + i / 10, f):
            got.append(i / 10)
    assert len(got) == 4 and min(np.diff(got)) >= 5


def test_small_thing_stays_below_the_threshold():
    m = Motion((0, 0, 100, 100), sensitivity=50, threshold=47)
    m.step(0, np.zeros((100, 100)))
    f = np.zeros((100, 100))
    f[:, :46] = 255
    assert not m.step(1, f)
    f[:, :48] = 255
    assert m.step(2, f)
