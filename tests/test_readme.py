"""The numbers of both pages come from results.json."""
import json
import re

import pytest

from cctvplan.cli import main

from .conftest import ROOT

R = json.loads((ROOT / "results.json").read_text(encoding="utf-8"))
PAGES = ["README.md", "README.pl.md"]


def page_text(page):
    """The page, a decimal comma in Polish becomes a point."""
    text = (ROOT / page).read_text(encoding="utf-8")
    return re.sub(r"(?<=\d),(?=\d)", ".", text) if page.endswith("pl.md") else text


def rates(noise):
    """Mbit/s of the drawn films: the empty shop, then with a person."""
    return [r["mbit_per_s"] for r in R["bitrate"] if r["noise"] == noise]


def wanted():
    light, dark = rates(0), rates(5)
    out = [f"{R['first_guess']['floor_m2']:.0f} m²", str(R["candidates"])]
    out += [f"{max(v['blind_m2'] for v in R['exchange']):.1f}", f"{R['third_camera_private_m2']:.2f} m²"]
    out += [f"{R['first_guess']['walk']['length_m']:.0f} m", f"{R['first_guess']['walk']['unseen_m']:.1f} m"]
    out += [f"{R['lens']['reach_m'][k]:.1f} m" for k in ("detect", "observe", "recognise", "identify")]
    out += [f"{v:.1f}" for v in light + dark] + [f"{r['gb_per_day']:.1f}" for r in R["bitrate"]] + [f"{100 * (light[1] / light[0] - 1):.0f} %"]
    out += [f"{b / a:.1f}" for a, b in zip(light, dark, strict=True)]
    out += [str(R["disk"]["four_cameras_4mbit_30_days_gb"]), f"{R['disk']['folder_10GB_hours']['4']:.1f}"]
    out += [f"{v['film_s']:.0f}" for v in R["laboratory"].values()] + [f"{v['separate_films_s']}" for v in R["laboratory"].values()]
    return out


@pytest.mark.parametrize("page", PAGES)
def test_numbers(page):
    text = page_text(page)
    missing = [n for n in wanted() if n not in text]
    assert not missing


@pytest.mark.parametrize("page", PAGES)
def test_main_sentences_and_table(page):
    """These numbers stand more than once on the page, so every place is compared as a whole."""
    text, guess, best = page_text(page), R["first_guess"], R["best"]
    a, b, c = (f"{v:.1f}" for v in (guess["blind_m2"], best[2]["blind_m2"], best[3]["blind_m2"]))
    private, floor, peak = f"{guess['private_seen_m2']:.1f}", f"{guess['floor_m2']:.0f}", f"{max(v['blind_m2'] for v in R['exchange']):.1f}"
    lines = {
        "README.md": [f"leaves {a} of {floor} m² unseen. After the search the same three cameras leave {b} m², and four leave {c} m².", f"shows {private} of the 6 m²",
                      f"grows from {a} to {peak} square metres, falls to {b}, and with a fourth camera to {c}]", f"Three cameras now leave {b} m² blind"],
        "README.pl.md": [f"nie widzą {a} ze {floor} m². Po wyszukiwaniu te same trzy kamery nie widzą {b} m², a cztery {c} m².", f"pokazywało też {private} z 6 m²",
                         f"rośnie z {a} do {peak} metra kwadratowego, potem maleje do {b}, a z czwartą kamerą do {c}]", f"Trzy kamery nie widzą teraz {b} m²"]}[page]
    lines += [" | " + " | ".join(f"{v['blind_m2']:.1f}" for v in best) + " |", " | " + " | ".join(f"{100 * v['enough_share']:.1f} %" for v in best) + " |"]
    assert [v for v in lines if v not in text] == []


def test_places_from_the_search_do_not_show_the_fitting_rooms():
    """On a grid of 1 cm, at twenty heights. The steps of the search in the film end without them too."""
    assert [v["private_seen_fine_m2"] for v in R["best"]] == [0] * 6
    assert R["exchange"][-1]["private_seen_m2"] == 0 and all(v["private_seen_m2"] == 0 for v in R["exchange_with_a_fourth"])


def test_nobody_is_lost_with_four_cameras():
    assert R["best"][3]["walk"]["unseen_m"] == 0


def test_the_noise_decides_about_the_disk():
    """The pages say: with a noise of 4 levels about twice the disk, with 3 less than with the lamps on."""
    assert all(1.8 < b / a < 2.3 for a, b in zip(rates(0), rates(4), strict=True))
    assert all(b < a for a, b in zip(rates(0), rates(3), strict=True))


def test_pairs():
    n = R["candidates"]
    assert R["pair"]["tried"] == n * (n - 1) // 2
    assert R["pair"]["all_pairs"] == R["pair"]["search"]
    assert f"{R['pair']['tried']:,}" in (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"{R['pair']['tried']:,}".replace(",", " ") in (ROOT / "README.pl.md").read_text(encoding="utf-8")


def test_pages_have_the_same_pictures_and_sections():
    a, b = ((ROOT / p).read_text(encoding="utf-8") for p in PAGES)
    pictures = re.findall(r"docs/assets/[\w.]+", a)
    assert pictures == re.findall(r"docs/assets/[\w.]+", b)
    assert all((ROOT / p).exists() for p in pictures)
    assert a.count("\n## ") == b.count("\n## ")


@pytest.mark.parametrize("page", PAGES)
def test_example_on_the_page_is_a_plan(page, tmp_path, capsys):
    text = (ROOT / page).read_text(encoding="utf-8")
    f = tmp_path / "room.yaml"
    f.write_text(re.search(r"```yaml\n(.*?)```", text, re.S).group(1), encoding="utf-8")
    assert main(["search", str(f), "-n", "1"]) == 0
    assert "blind" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        main(["view", str(f)])
    assert "no cameras" in capsys.readouterr().err
