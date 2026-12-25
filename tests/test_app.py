"""Startet die Streamlit-App headless und klickt jede Seite und die wichtigsten Auswahlen durch."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "streamlit_app.py")
SEITEN = ["ueberblick", "einnahmen", "ausgaben", "produktgruppen", "aemter", "investitionen", "plan-ist", "daten"]


def starte(seite: str = "ueberblick") -> AppTest:
    at = AppTest.from_file(APP, default_timeout=120)
    at.session_state["testseite"] = seite
    at.run()
    assert not at.exception, at.exception
    return at


def texte(at: AppTest) -> str:
    return "\n".join(m.value for m in at.markdown)


@pytest.mark.parametrize("seite", SEITEN)
def test_jede_seite_laeuft(seite):
    starte(seite)


def test_ueberblick_zeigt_kennzahlen_und_herkunft():
    text = texte(starte())
    assert "Erträge 2026" in text and "Mio. €" in text
    assert "Eigene Steuern der Stadt" in text and "Schlüsselzuweisungen des Landes" in text


@pytest.mark.parametrize("jahr", [2014, 2016, 2019, 2021, 2025, 2031])
def test_jahre_auf_allen_hauptseiten(jahr):
    for seite in ["ueberblick", "einnahmen", "ausgaben", "produktgruppen"]:
        at = starte(seite)
        at.sidebar.selectbox[0].select(jahr).run()
        assert not at.exception, (seite, jahr, at.exception)


def test_einnahmen_nennen_steuern_und_gebuehren():
    at = starte("einnahmen")
    text = texte(at)
    assert "Gewerbesteuer" in text and "Gemeindeanteil Einkommensteuer" in text
    art = next(s for s in at.selectbox if s.label == "Art")
    assert "Leistungsentgelte" in art.value
    gruppe = next(s for s in at.selectbox if s.label == "Erläuterung der Produktgruppe")
    buerger = next(o for o in gruppe.options if o.startswith("0207"))
    gruppe.select(buerger).run()
    assert not at.exception
    assert "Reisepässe" in texte(at)


def test_steckbrief_schultraeger():
    at = starte("produktgruppen")
    text = texte(at)
    assert "0301 Schulträgeraufgaben" in text and "Schulgesetz NRW" in text
    produkt = next(s for s in at.selectbox if s.label == "Details zu")
    assert any(o.startswith("030110") for o in produkt.options)
    kennzahl = next(s for s in at.selectbox if s.label == "Kennzahl")
    assert "Grundschulen" in kennzahl.options


def test_alle_produktgruppen_laufen():
    at = starte("produktgruppen")
    auswahl = next(s for s in at.selectbox if s.label == "Produktgruppe")
    for option in auswahl.options:
        auswahl.select(option).run()
        assert not at.exception, (option, at.exception)
        auswahl = next(s for s in at.selectbox if s.label == "Produktgruppe")


def test_plan_gegen_ist_fuer_alle_jahre():
    at = starte("plan-ist")
    auswahl = next(s for s in at.selectbox if s.label == "Jahr mit Rechnungsergebnis")
    optionen = [int(o) for o in auswahl.options]
    assert {2016, 2017, 2018, 2020, 2021, 2023, 2025} <= set(optionen)
    for jahr in optionen:
        auswahl.select(jahr).run()
        assert not at.exception, (jahr, at.exception)
