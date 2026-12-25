"""Prüft die veröffentlichten Tabellen in data/ gegen Eckwerte aus den Rohdaten der Stadt."""

from pathlib import Path

import pandas as pd
import pytest

DATA = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture(scope="module")
def ueberblick() -> pd.DataFrame:
    return pd.read_csv(DATA / "ueberblick.csv").set_index(["stand", "jahr", "typ"])


def test_eckwerte(ueberblick):
    # Summen über alle Teilergebnispläne, von Hand aus den Roh-CSVs der Stadt nachgerechnet
    assert ueberblick.loc[("HH 2018", 2016, "Ist"), "ergebnis_eur"] == pytest.approx(152_337_305.05)
    assert ueberblick.loc[("HH 2016/2017", 2014, "Ist"), "aufwendungen_eur"] == pytest.approx(3_915_634_590.67)
    assert ueberblick.loc[("HH 2018", 2021, "Plan"), "steuern_eur"] == pytest.approx(2_546_155_000)


def test_ergebnis_ist_ertrag_minus_aufwand(ueberblick):
    diff = ueberblick["ertraege_eur"] - ueberblick["aufwendungen_eur"] - ueberblick["ergebnis_eur"]
    assert diff.abs().max() < 0.05


def test_plan_2017_in_beiden_fassungen_gleich(ueberblick):
    # 2016/2017 war ein Doppelhaushalt; der HH 2018 übernimmt den beschlossenen Plan 2017 unverändert.
    a = ueberblick.loc[("HH 2016/2017", 2017, "Plan")]
    b = ueberblick.loc[("HH 2018", 2017, "Plan")]
    assert a["ergebnis_eur"] == pytest.approx(b["ergebnis_eur"])


def test_interne_leistungen_heben_sich_auf():
    df = pd.read_csv(DATA / "ergebnisplan.csv")
    intern = df[df["art"] == "Intern"].groupby(["stand", "jahr"])["betrag_eur"].sum()
    assert intern.abs().max() < 1


def test_aemter_und_produkte_ergeben_dieselbe_summe():
    produkt = pd.read_csv(DATA / "ergebnisplan.csv").groupby(["stand", "jahr", "art"])["betrag_eur"].sum()
    amt = pd.read_csv(DATA / "aemter.csv").groupby(["stand", "jahr", "art"])["betrag_eur"].sum()
    vergleich = pd.concat([produkt, amt], axis=1, keys=["produkt", "amt"]).dropna()
    rel = ((vergleich["produkt"] - vergleich["amt"]).abs() / vergleich["produkt"].abs().clip(lower=1)).drop(
        index="Intern", level="art"
    )
    assert rel.max() < 0.001, rel.sort_values().tail()
