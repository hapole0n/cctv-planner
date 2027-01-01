import csv
from pathlib import Path

import pytest

from cctvplan.storage import gigabytes, hours_on, load, recorded, seconds

DATA = Path(__file__).resolve().parents[1] / "data"


def alarms(name):
    with open(DATA / "lab_alarms.csv", encoding="utf-8") as f:
        return [float(r["seconds"]) for r in csv.DictReader(f) if r["list"] == name]


def test_disk_with_a_known_answer():
    # 8 Mbit/s is 1 MB/s, a day has 86400 s: 86.4 GB
    assert gigabytes(8, 24) == pytest.approx(86.4)
    assert gigabytes(8, 24, 3) == pytest.approx(259.2)
    assert hours_on(86.4, 8, reserve=0) == pytest.approx(24)
    assert hours_on(10, 4) == pytest.approx(9.5e9 * 8 / 4e6 / 3600)


def test_pieces_that_touch_are_one():
    assert recorded([100], 30, 30) == [(70, 130)]
    assert recorded([100, 160], 30, 30) == [(70, 190)]
    assert recorded([161, 100], 30, 30) == [(70, 130), (131, 191)]
    assert recorded([], 30, 30) == []


def test_measured_alarms_make_one_film_each():
    """The alarms of the laboratory come closer than 60 s, so each list is one film."""
    for name, count, total in (("A", 5, 162), ("B", 7, 169)):
        t = alarms(name)
        assert len(t) == count
        assert seconds(recorded(t)) == total


def test_measured_alarms_respect_the_quiet_time():
    """The setting was 5 s, the shortest distance of two alarms in both lists is 6 s."""
    d = [b - a for n in "AB" for a, b in zip(alarms(n), alarms(n)[1:], strict=False)]
    assert min(d) == 6


def test_clock_and_seconds_agree():
    with open(DATA / "lab_alarms.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    first = {}
    for r in rows:
        h, m, s = map(int, r["camera_clock"].split(":"))
        t = 3600 * h + 60 * m + s
        assert t - first.setdefault(r["list"], t) == float(r["seconds"])


def test_network():
    v = load(4, 4, viewers=1, link=100)
    assert v == {"in_mbit": 16, "out_mbit": 16, "link_share": .16}
    assert load(4, 4, viewers=2, view_mbit=.5)["out_mbit"] == 4


def test_defaults_of_the_program_are_the_settings_from_class():
    import inspect

    from cctvplan.analytics import Motion

    with open(DATA / "lab_settings.csv", encoding="utf-8") as f:
        v = {r["setting"]: float(r["value"]) for r in csv.DictReader(f)}
    piece = inspect.signature(recorded).parameters
    assert (piece["before"].default, piece["after"].default) == (v["before the alarm"], v["after the alarm"])
    assert inspect.signature(hours_on).parameters["reserve"].default == v["capacity threshold"] / 100
    m = Motion((0, 0, 1, 1))
    assert (m.sensitivity, m.threshold, m.quiet) == (v["sensitivity"], v["threshold"], v["remove jitter (quiet time between alarms)"])
