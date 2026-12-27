"""The numbers of both pages come from results.json."""
import json
import re

import pytest

from cctvplan.cli import main

from .conftest import ROOT

R = json.loads((ROOT / "results.json").read_text(encoding="utf-8"))


def wanted():
    best = R["best"]
    rates = [r["mbit_per_s"] for r in R["bitrate"]]
    out = [f"{v['blind_m2']:.1f}" for v in best] + [f"{100 * v['enough_share']:.1f} %" for v in best]
    out += [f"{R['first_guess']['blind_m2']:.1f}", f"{R['first_guess']['private_seen_m2']:.1f}", f"{R['first_guess']['floor_m2']:.0f} m²", str(R["candidates"])]
    out += [f"{R['first_guess']['walk']['length_m']:.0f} m", f"{R['first_guess']['walk']['unseen_m']:.1f} m"]
    out += [f"{R['lens']['reach_m'][k]:.1f} m" for k in ("detect", "observe", "recognise", "identify")]
    out += [f"{v:.1f}" for v in rates] + [f"{r['gb_per_day']:.1f}" for r in R["bitrate"]] + [f"{100 * (rates[1] / rates[0] - 1):.0f} %"]
    out += [f"{rates[3] / rates[1]:.1f}", f"{rates[2] / rates[0]:.1f}"]
    out += [str(R["disk"]["four_cameras_4mbit_30_days_gb"]), f"{R['disk']['folder_10GB_hours']['4']:.1f}"]
    out += [f"{v['film_s']:.0f}" for v in R["laboratory"].values()] + [f"{v['separate_films_s']}" for v in R["laboratory"].values()]
    return out


@pytest.mark.parametrize("page", ["README.md", "README.pl.md"])
def test_numbers(page):
    text = (ROOT / page).read_text(encoding="utf-8")
    if page.endswith("pl.md"):
        text = re.sub(r"(?<=\d),(?=\d)", ".", text)
    missing = [n for n in wanted() if n not in text]
    assert not missing


def test_fitting_rooms_on_a_grid_of_1_cm():
    assert [v["private_seen_1cm_m2"] for v in R["best"][:4]] == [0, 0, 0, 0]
    assert [f"{v['private_seen_1cm_m2']:.2f}" for v in R["best"][4:]] == ["0.04", "0.04"]


def test_nobody_is_lost_with_four_cameras():
    assert R["best"][3]["walk"]["unseen_m"] == 0


def test_pairs():
    n = R["candidates"]
    assert R["pair"]["tried"] == n * (n - 1) // 2
    assert R["pair"]["all_pairs"] == R["pair"]["search"]
    assert f"{R['pair']['tried']:,}" in (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"{R['pair']['tried']:,}".replace(",", " ") in (ROOT / "README.pl.md").read_text(encoding="utf-8")


def test_pages_have_the_same_pictures_and_sections():
    a, b = ((ROOT / p).read_text(encoding="utf-8") for p in ("README.md", "README.pl.md"))
    pictures = re.findall(r"docs/assets/[\w.]+", a)
    assert pictures == re.findall(r"docs/assets/[\w.]+", b)
    assert all((ROOT / p).exists() for p in pictures)
    assert a.count("\n## ") == b.count("\n## ")


@pytest.mark.parametrize("page", ["README.md", "README.pl.md"])
def test_example_on_the_page_is_a_plan(page, tmp_path, capsys):
    text = (ROOT / page).read_text(encoding="utf-8")
    f = tmp_path / "room.yaml"
    f.write_text(re.search(r"```yaml\n(.*?)```", text, re.S).group(1), encoding="utf-8")
    assert main(["search", str(f), "-n", "1"]) == 0
    assert "blind" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        main(["view", str(f)])
    assert "no cameras" in capsys.readouterr().err
