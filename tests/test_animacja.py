"""Animacja symulatora: mały przykład policzony ręcznie i zgodność pliku GIF z zapisanymi liczbami."""

import json
import re

import pandas as pd
import pytest
from PIL import Image

from kawiarnie.animacja import DANE, GIF, MIARY, more_shortages_from, running_totals, shown_at_the_end
from kawiarnie.config import DOCS, RAW, ROOT

KOLUMNY = ["waste_current", "waste_forecast", "shortage_current", "shortage_forecast"]


@pytest.fixture(scope="module")
def totals() -> pd.DataFrame:
    return running_totals(pd.read_csv(DANE, parse_dates=["full_date"]))


def small(shortage_forecast: list[int]) -> pd.DataFrame:
    """Cztery dni, w których obecny sposób daje codziennie 10 zł strat i 10 zł braków, a prognoza 8 zł strat."""
    return pd.DataFrame({"full_date": pd.date_range("2025-12-01", periods=4), "waste_current": 10, "waste_forecast": 8,
                         "shortage_current": 10, "shortage_forecast": shortage_forecast})


def test_running_totals_by_hand():
    out = running_totals(small([5, 12, 14, 13]))
    assert out.waste_diff.tolist() == [-2, -4, -6, -8]
    assert out.shortage_diff.tolist() == [-5, -3, 1, 4]
    assert more_shortages_from(out) == 2
    assert shown_at_the_end(out) == {
        "straty obecnie": "40", "straty według prognozy": "32", "straty zmiana": "-20,0%",
        "braki obecnie": "40", "braki według prognozy": "44", "braki zmiana": "+10,0%", "więcej braków od": "3 grudnia"}


def test_data_that_contradict_the_title_are_refused():
    with pytest.raises(ValueError, match="tytułu animacji"):
        more_shortages_from(running_totals(small([5, 5, 5, 5])))


def test_every_day_of_the_quarter_is_saved(totals):
    assert totals.index.tolist() == pd.date_range("2025-10-01", "2025-12-31").tolist()
    assert (pd.read_csv(DANE)[KOLUMNY] >= 0).all().all()


def test_totals_agree_with_saved_numbers(totals):
    if (RAW / "_kalibracja.json").exists():
        pytest.skip("docs/liczby.json powstał na tym komputerze od nowa, a animacja pokazuje opublikowane uruchomienie")
    saved = json.loads((DOCS / "liczby.json").read_text(encoding="utf-8"))
    names = ["StratyObecne", "StratyPrognoza", "BrakiObecne", "BrakiPrognoza"]
    assert totals[KOLUMNY].iloc[-1].tolist() == pytest.approx([saved[n]["wartosc"] for n in names], abs=0.001)


def test_the_file_was_drawn_from_the_same_numbers(totals):
    with Image.open(GIF) as picture:
        assert json.loads(picture.info["comment"]) == shown_at_the_end(totals)
        assert picture.width == 900
        assert picture.n_frames == len(totals) + 1, "jedna klatka na dzień i wynik na początku"


def test_both_readme_files_give_the_same_numbers(totals):
    end = shown_at_the_end(totals)
    november, before = totals.loc["2025-11-30"], totals.loc["2025-12-23"]
    amounts = [*(end[f"{m} {s}"] for m in MIARY for s in ("obecnie", "według prognozy")),
               *(f"{abs(x):.0f}" for x in (november.waste_diff, november.shortage_diff, totals.waste_diff.iloc[-1] - before.waste_diff))]
    percents = [end[f"{m} zmiana"].strip("+-") for m in MIARY]
    for file, date in (("README.md", "5 grudnia"), ("README.en.md", "5 December")):
        text = (ROOT / file).read_text(encoding="utf-8")
        alt = re.search(r'<img src="docs/symulacja.gif" alt="([^"]+)"', text)[1]
        about = text[text.index("docs/symulacja.gif"):][:1600]
        # Zapis liczb zależy od języka: 12 217 i 9,6% albo 12,217 i 9.6%.
        plain = re.sub(r"(?<=\d)[ ,](?=\d{3}\b)", "", about).replace(",", ".")
        assert [a for a in amounts if not re.search(rf"\b{a.replace(' ', '')}\b", plain)] == [], file
        for part in (alt.replace(",", "."), text.replace(",", ".")):
            assert [p for p in percents if p.replace(",", ".") not in part] == [], file
        assert date in alt and about.count(date) == 2
