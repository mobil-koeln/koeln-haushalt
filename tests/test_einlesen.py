from pathlib import Path

import pytest

from koeln_haushalt import einlesen
from koeln_haushalt.build import ueberblick

ERGEBNIS_CSV = (
    "Produktbereich;Teilplan;Teilplanzeile;IST_2016;Plan_2017\r\n"
    "01 - Innere Verwaltung;0101 - Politische Gremien, Verwaltung;01 - Steuern und ähnliche Abgaben;-1000,5;-1100\r\n"
    "01 - Innere Verwaltung;0101 - Politische Gremien, Verwaltung;11 - Personalaufwendungen;800;900,25\r\n"
    "01 - Innere Verwaltung;0101 - Politische Gremien, Verwaltung;27 - Interne Leistungsbeziehung (Aufwand / (-) Ertrag);50;\r\n"
)

INVEST_CSV = (
    "FISTL;ZEILE_INV;ART;IST_2016;PLAN_2017;BISHER_BEREITGESTELLT;AMT;AMT_BEZ;DEZ_AD;DEZ_BEZ\r\n"
    "2999-1601-0-K000-Kommunalinvestitionsförderungsgesetz;4;PLAN;10;20;30;66;Amt für Straßen;6;Dezernat VI\r\n"
    "0000-0101-0-0001-Beschaffung;1;VE;0;5;;01;Amt der OB;O;Dezernat OB\r\n"
    ";;;;;;;;;\r\n"
)


@pytest.fixture
def datei(tmp_path: Path):
    def schreibe(text: str, encoding: str) -> Path:
        pfad = tmp_path / f"daten_{encoding}.csv"
        pfad.write_bytes(text.encode(encoding))
        return pfad

    return schreibe


@pytest.mark.parametrize(("text", "erwartet"), [("-39406,75", -39406.75), ("1.234,5", 1234.5), ("", 0.0), (" 7 ", 7.0)])
def test_zahl(text, erwartet):
    assert einlesen.zahl(text) == erwartet


def test_teile_trennt_nur_am_ersten_bindestrich():
    assert einlesen.teile("12 - Verkehrsflächen und -anlagen, ÖPNV") == ("12", "Verkehrsflächen und -anlagen, ÖPNV")


@pytest.mark.parametrize("encoding", ["utf-8", "cp1252"])
def test_ergebnisplan_beide_zeichensaetze_und_vorzeichen(datei, encoding):
    df = einlesen.ergebnisplan(datei(ERGEBNIS_CSV, encoding), "HH 2018", "produkt")
    assert set(df["produktbereich"]) == {"Innere Verwaltung"}
    assert set(df["teilplan"]) == {"Politische Gremien, Verwaltung"}
    steuern = df[(df["zeile_nr"] == 1) & (df["jahr"] == 2016)].iloc[0]
    assert steuern["art"] == "Ertrag" and steuern["typ"] == "Ist" and steuern["betrag_eur"] == 1000.5
    personal = df[(df["zeile_nr"] == 11) & (df["jahr"] == 2017)].iloc[0]
    assert personal["art"] == "Aufwand" and personal["typ"] == "Plan" and personal["betrag_eur"] == 900.25
    assert df[df["zeile_nr"] == 27]["art"].unique().tolist() == ["Intern"]


def test_ueberblick_rechnet_ergebnis_ohne_interne_leistungen(datei):
    df = einlesen.ergebnisplan(datei(ERGEBNIS_CSV, "utf-8"), "HH 2018", "produkt")
    u = ueberblick(df).set_index("jahr")
    assert u.loc[2016, "ertraege_eur"] == 1000.5
    assert u.loc[2016, "aufwendungen_eur"] == 800
    assert u.loc[2016, "ergebnis_eur"] == 200.5
    assert u.loc[2016, "steuern_eur"] == 1000.5


def test_unbekannte_zeile_bricht_ab(datei):
    text = ERGEBNIS_CSV.replace("11 - Personalaufwendungen", "99 - Neu")
    with pytest.raises(ValueError, match="Unbekannte Zeile"):
        einlesen.ergebnisplan(datei(text, "utf-8"), "HH 2018", "produkt")


def test_investitionen(datei):
    df = einlesen.investitionen(datei(INVEST_CSV, "cp1252"), "HH 2018")
    bau = df[(df["massnahme_nr"] == "2999-1601-0-K000") & (df["jahr"] == 2017)].iloc[0]
    assert bau["massnahme"] == "Kommunalinvestitionsförderungsgesetz"
    assert bau["teilplan_nr"] == "1601" and bau["dezernat"] == "VI"
    assert bau["richtung"] == "Auszahlung" and bau["art"] == "Ansatz" and bau["betrag_eur"] == 20
    assert bau["bisher_bereitgestellt_eur"] == 30
    ve = df[df["massnahme_nr"] == "0000-0101-0-0001"]
    assert set(ve["art"]) == {"Verpflichtungsermächtigung"} and set(ve["richtung"]) == {"Einzahlung"}


def test_downloads_wiederholen_abgebrochene_verbindungen():
    from koeln_haushalt.quellen import sitzung

    retry = sitzung().get_adapter("https://www.offenedaten-koeln.de").max_retries
    assert retry.total >= 3 and 503 in retry.status_forcelist
