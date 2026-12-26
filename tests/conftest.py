from pathlib import Path

import pytest

from cctvplan.plan import Plan

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def shop() -> Plan:
    return Plan.load(ROOT / "plans/shop.yaml")


@pytest.fixture(scope="session")
def hall() -> Plan:
    """An empty hall of 10 x 6 m with one tall box and one low box."""
    p = Plan.load(ROOT / "plans/shop.yaml")
    p.size, p.closed, p.private, p.zones, p.cameras = (10, 6), [], [], [], []
    p.boxes = [{"at": [4, 2, 5, 4], "height": 3.0, "kind": "wall"}, {"at": [7, 0, 8, 1], "height": 1.2, "kind": "clothes"}]
    return p
