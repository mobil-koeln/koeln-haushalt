"""Startet die Streamlit-App headless und klickt jede Seite und die wichtigsten Auswahlen durch."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "streamlit_app.py")
SEITEN = ["ueberblick", "erkunden", "einnahmen", "ausgaben", "produktgruppen", "aemter", "investitionen", "plan-ist", "daten"]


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
    for seite in ["ueberblick", "erkunden", "einnahmen", "ausgaben", "produktgruppen"]:
        at = starte(seite)
        at.sidebar.selectbox[0].select(jahr).run()
        assert not at.exception, (seite, jahr, at.exception)


def test_einnahmen_nennen_steuern_und_gebuehren():
    at = starte("einnahmen")
    text = texte(at)
    assert "Gewerbesteuer" in text and "Gemeindeanteil Einkommensteuer" in text


def erkunde(**parameter: str) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=120)
    at.session_state["testseite"] = "erkunden"
    for k, v in parameter.items():
        at.query_params[k] = v
    at.run()
    assert not at.exception, at.exception
    return at


def klicke(at: AppTest, beginn: str) -> AppTest:
    next(b for b in at.button if b.label.startswith(beginn)).click().run()
    assert not at.exception, at.exception
    return at


def test_erkunden_klick_fuer_klick_bis_zum_einzelnen_zuschuss():
    at = erkunde()
    klicke(at, "06 Kinder")
    klicke(at, "0603 Kindertagesbetreuung")
    klicke(at, "Transfers")
    assert at.query_params["pg"] == "0603" and at.query_params["zeile"] == "15"
    text = texte(at)
    assert "Einzelposten" in text and "Betriebskosten Kitas" in text and "420,6 Mio. €" in text
    # Pfad zurück und hinüber zu den Einnahmen derselben Produktgruppe
    klicke(at, "Zu den Einnahmen dieser Produktgruppe")
    assert at.query_params["art"] == "Ertrag" and at.query_params["pg"] == "0603" and "zeile" not in at.query_params
    klicke(at, "Alle Einnahmen")
    assert "pg" not in at.query_params


def test_erkunden_nach_art_und_gegenseite():
    at = erkunde(art="Ertrag", nach="art")
    klicke(at, "Steuern")
    klicke(at, "16 Allgemeine")
    klicke(at, "1601 Allgemeine")
    assert "Gewerbesteuer" in texte(at)
    at = erkunde(pg="0301")
    richtung = next(s for s in at.segmented_control if s.label == "Richtung")
    richtung.set_value("Einnahmen").run()
    assert at.query_params["art"] == "Ertrag" and at.query_params["pg"] == "0301"


def test_erkunden_ignoriert_unsinn_in_der_url():
    erkunde(art="x", pb="99", pg="abc", zeile="77,foo")


@pytest.mark.parametrize("seite,zeile", [("einnahmen", "Kostenerstattungen"), ("ausgaben", "05 Soziale"),
                                         ("ueberblick", "Gebühren und Entgelte"), ("produktgruppen", "Personal")])
def test_listen_fuehren_in_den_explorer(seite, zeile):
    at = klicke(starte(seite), zeile)
    assert "erkunden" in texte(at)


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


def test_erlaeuterung_als_tabelle():
    import re

    at = erkunde(pg="0603", zeile="15")
    assert not at.exception
    quelle = Path(APP).read_text(encoding="utf-8")
    raum: dict = {"re": re, "html": __import__("html")}
    exec(quelle[quelle.index("BETRAG = re.compile"):quelle.index("def zeige_erlaeuterung")], raum)
    h = raum["erlaeuterung_html"]("Zuschüsse (in €):\n | Ergebnis 2025 | Plan 2026\nKitas <b> | 0 (in Miete enthal- ten) | 1.000\nSumme | 0 | 1.000", 2026)
    assert h.count("<table>") == 1 and "&lt;b&gt;" in h
    assert '<tr class="summe">' in h and '<th scope="col" class="zahl jahr"><small>Plan</small>2026</th>' in h


def test_jahr_steht_immer_in_der_url():
    at = erkunde(jahr="2023", pg="0603", zeile="15")
    assert at.sidebar.selectbox[0].value == 2023 and "Einzelposten · 2023" in texte(at)
    klicke(at, "Alle Ausgaben")  # bleibt beim Navigieren
    assert at.query_params["jahr"] == "2023" and "pg" not in at.query_params


@pytest.mark.parametrize("jahr", ["1999", "abc", ""])
def test_unbekanntes_jahr_in_der_url(jahr):
    assert erkunde(jahr=jahr).sidebar.selectbox[0].value == 2026


@pytest.mark.parametrize("seite, text", [("investitionen", "Auszahlungen 2023"), ("plan-ist", "Erträge 2023")])
def test_jahr_gilt_auch_auf_seiten_mit_eigener_jahresauswahl(seite, text):
    at = AppTest.from_file(APP, default_timeout=120)
    at.session_state["testseite"] = seite
    at.query_params["jahr"] = "2023"
    at.run()
    assert not at.exception and text in texte(at)
