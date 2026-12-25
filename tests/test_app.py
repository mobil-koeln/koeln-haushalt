"""Startet die Streamlit-App headless und klickt die wichtigsten Auswahlen durch."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "streamlit_app.py")


@pytest.fixture
def app() -> AppTest:
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    assert not at.exception, at.exception
    return at


def test_startet_mit_kennzahlen(app):
    assert app.title[0].value == "Haushalt Köln"
    werte = {m.label: m.value for m in app.metric}
    assert werte["Erträge 2026"].endswith("Mio. €")


@pytest.mark.parametrize("jahr", list(range(2014, 2032)))
def test_jedes_jahr_laeuft(app, jahr):
    app.sidebar.selectbox[0].select(jahr).run()
    assert not app.exception, app.exception
    assert any(m.label == f"Aufwendungen {jahr}" for m in app.metric)


def test_masse_und_suche(app):
    for radio in app.radio:
        if radio.label == "Maß":
            radio.set_value("Zuschussbedarf (Aufwand − Ertrag)").run()
    app.text_input[0].input("Schule").run()
    assert not app.exception, app.exception


def test_plan_gegen_ist_fuer_alle_jahre(app):
    auswahl = next(s for s in app.selectbox if s.label == "Jahr mit Rechnungsergebnis")
    optionen = [int(o) for o in auswahl.options]
    assert {2016, 2017, 2018, 2020, 2021, 2023, 2025} <= set(optionen)
    for jahr in optionen:
        auswahl.select(jahr).run()
        assert not app.exception, (jahr, app.exception)
