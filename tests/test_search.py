import itertools

import numpy as np
import pytest

from cctvplan.search import Table, improve, places
from cctvplan.vision import private_seen, summary


@pytest.fixture(scope="module")
def table(shop):
    return Table.build(shop, places(shop, step=1.5, headings=(-45, 0, 45), tilts=(20,)), .5)


def test_places_are_free_and_do_not_look_into_private_rooms(shop):
    p = places(shop, step=2.0, headings=(-45, 0, 45), tilts=(20,))
    assert len(p) > 30
    assert private_seen(shop, p, .3) == 0
    for c in p:
        assert 0 < c.x < 18 and 0 < c.y < 11


def test_best_pair_is_the_best_of_all_pairs(table):
    n = min(len(table.cameras), 60)
    small = Table(table.cameras[:n], table.values[:n], table.weight)
    want = max(small.score(p) for p in itertools.combinations(range(n), 2))
    assert small.score(small.best_pair()) == pytest.approx(want)


def test_search_finds_the_proven_best_pair(table):
    assert table.score(table.search(2)) == pytest.approx(table.score(table.best_pair()))


def test_limit_holds(table):
    rng = np.random.default_rng(6)
    top = table.score(table.best_pair())
    for _ in range(20):
        pair = list(rng.choice(len(table.cameras), 2, replace=False))
        assert table.limit(pair) >= top - 1e-9


def test_exchange_never_gets_worse(table):
    s = [table.score(v) for v in table.exchange([0, 1, 2])]
    assert all(b > a for a, b in itertools.pairwise(s))


def test_program_beats_the_first_guess(shop):
    t, steps = improve(shop)
    now = [t.cameras[i] for i in steps[-1]]
    a, b = summary(shop, shop.cameras), summary(shop, now)
    assert b["blind_m2"] < .6 * a["blind_m2"]
    assert b["enough_share"] > a["enough_share"]
    assert b["private_seen_m2"] == 0 < a["private_seen_m2"]
