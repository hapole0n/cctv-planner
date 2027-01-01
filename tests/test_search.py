import itertools
from dataclasses import replace

import pytest

from cctvplan.search import Table, improve, places
from cctvplan.vision import private_seen, summary


@pytest.fixture(scope="module")
def table(shop):
    return Table.build(shop, places(shop, step=1.5, headings=(-45, 0, 45), tilts=(20,)), .5)


def test_places_are_free_and_do_not_look_into_private_rooms(shop):
    p = places(shop, step=2.0, headings=(-45, 0, 45), tilts=(20,))
    assert len(p) > 30
    assert max(private_seen(shop, [c], .03) for c in p) < .1          # the search looks every 0.1 m, a sliver can be left
    for c in p:
        assert 0 < c.x < 18 and 0 < c.y < 11


def test_a_corner_is_offered_once(shop):
    """Two walls meet in a corner and both offer a camera there, with the same direction."""
    p = places(replace(shop, private=[]), step=2.0, headings=(-45, 0, 45), tilts=(20,))
    assert shop.lens.at(.05, .05, 45, 20) in p
    assert len(set(p)) == len(p)


def test_best_pair_is_the_best_of_all_pairs(table):
    n = min(len(table.cameras), 60)
    small = Table(table.cameras[:n], table.values[:n], table.weight)
    want = max(small.score(p) for p in itertools.combinations(range(n), 2))
    assert small.score(small.best_pair()) == pytest.approx(want)


def test_search_finds_the_proven_best_pair(table):
    assert table.score(table.search(2)) == pytest.approx(table.score(table.best_pair()))


def test_cameras_are_numbered_from_left_to_right(table):
    c = [table.cameras[i] for i in table.search(4)]
    assert c == sorted(c, key=lambda v: (v.x, v.y, v.yaw))


def test_exchange_never_gets_worse(table):
    s = [table.score(v) for v in table.exchange([0, 1, 2])]
    assert all(b > a for a, b in itertools.pairwise(s))


def test_program_beats_the_first_guess(shop):
    t, steps = improve(shop)
    now = [t.cameras[i] for i in steps[-1]]
    a, b = summary(shop, shop.cameras), summary(shop, now)
    assert b["blind_m2"] < .7 * a["blind_m2"]
    assert b["enough_share"] > a["enough_share"]
    assert b["private_seen_m2"] == 0 < a["private_seen_m2"]
