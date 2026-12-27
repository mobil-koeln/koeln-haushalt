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
    # Die PDFs runden jede Zeile auf ganze Euro; über rund 100 Teilpläne bleiben so wenige hundert Euro Rest.
    assert intern.abs().max() < 1_000


def test_aemter_und_produkte_ergeben_dieselbe_summe():
    produkt = pd.read_csv(DATA / "ergebnisplan.csv").groupby(["stand", "jahr", "art"])["betrag_eur"].sum()
    amt = pd.read_csv(DATA / "aemter.csv").groupby(["stand", "jahr", "art"])["betrag_eur"].sum()
    vergleich = pd.concat([produkt, amt], axis=1, keys=["produkt", "amt"]).dropna()
    rel = ((vergleich["produkt"] - vergleich["amt"]).abs() / vergleich["produkt"].abs().clip(lower=1)).drop(
        index="Intern", level="art"
    )
    assert rel.max() < 0.001, rel.sort_values().tail()


def test_teilplaene_ergeben_den_gesamtergebnisplan():
    """Planjahre müssen auf wenige Euro zum amtlichen Gesamtergebnisplan passen. Bekannte Ausnahmen der Stadt:
    Ist-Spalten (dort fehlen Buchungen in den Teilplänen) und HH 2025/2026 ab 2027 (Produktbereich 18 ohne Teilplan)
    sowie der fortgeschriebene Plan 2018 im HH 2019."""
    k = pd.read_csv(DATA / "kontrolle.csv")
    ausnahmen = (k["typ"] != "Plan") | ((k["stand"] == "HH 2025/2026") & (k["jahr"] >= 2027)) | (
        (k["stand"] == "HH 2019") & (k["jahr"] == 2018)
    )
    assert k.loc[~ausnahmen, "differenz_eur"].abs().max() <= 20
    assert len(k) >= 40


def test_pdf_jahre_vorhanden(ueberblick):
    staende = set(ueberblick.index.get_level_values("stand"))
    assert {"HH 2019", "HH 2020/2021", "HH 2022", "HH 2023/2024", "HH 2025/2026", "HH 2027/2028"} <= staende
    assert ueberblick.loc[("HH 2027/2028", 2025, "Ist"), "ergebnis_eur"] == pytest.approx(-667_154_215, abs=1)


def lies(name: str) -> pd.DataFrame:
    return pd.read_csv(DATA / f"{name}.csv", dtype={"teilplan_nr": str, "produkt_nr": str, "massnahme_nr": str})


def test_steuern_nach_art():
    # HH 2027/2028, Band 1, S. 887 (Erläuterungen zu Produktgruppe 1601, Zeile 1)
    p = lies("posten")
    p = p[(p["stand"] == "HH 2027/2028") & (p["teilplan_nr"] == "1601") & (p["zeile_nr"] == 1) & (p["jahr"] == 2027)
          & (p["plan"] == "Teilergebnisplan")]
    werte = p.set_index("posten")["betrag_eur"]
    assert werte["Gewerbesteuer"] == 1_816_824_000
    assert werte["Gemeindeanteil an der Einkommensteuer"] == 786_025_721
    assert werte["Kompensationszahlungen Familienleistungsausgleich und Steuervereinfachungsgesetz"] == 76_851_151
    assert set(p.loc[p["posten"].str.contains("Einkommensteuer|Umsatzsteuer"), "quelle"]) == {"Anteil an Bundes-/Landessteuern"}
    assert p.loc[p["posten"] == "Hundesteuer", "quelle"].item() == "Eigene Steuern"
    # Summe der Steuerposten = Zeile 1 im Teilergebnisplan 1601
    e = lies("ergebnisplan")
    zeile1 = e[(e["stand"] == "HH 2027/2028") & (e["teilplan_nr"] == "1601") & (e["zeile_nr"] == 1) & (e["jahr"] == 2027)]
    assert p["betrag_eur"].sum() == pytest.approx(zeile1["betrag_eur"].sum(), rel=0.01)


def test_schluesselzuweisungen_vom_land():
    p = lies("posten")
    s = p[(p["stand"] == "HH 2027/2028") & (p["posten"] == "Schlüsselzuweisungen") & (p["jahr"] == 2027)]
    assert s["betrag_eur"].item() == 471_278_330 and s["quelle"].item() == "Land NRW"


def test_band3_grundschulen():
    # HH 2027/2028, Band 3, S. 129: 144 Grundschulen mit 39.280 Schüler*innen im Plan 2026
    k = lies("kennzahlen")
    g = k[(k["stand"] == "HH 2027/2028") & (k["produkt_nr"] == "030110") & (k["jahr"] == 2026)].set_index("schluessel")["wert"]
    assert g["Grundschulen"] == 144 and g["Schüler*innen"] == 39_280
    # dieselbe Kennzahl über alle Pläne: 141 Grundschulen im Ist 2021 (HH 2023/2024)
    alt = k[(k["stand"] == "HH 2023/2024") & (k["produkt_nr"] == "030110") & (k["schluessel"] == "Grundschulen")]
    assert alt.set_index("jahr")["wert"][2021] == 141


def test_band3_steckbriefe_vollstaendig():
    s = lies("steckbriefe")
    for stand, gruppen in s[s["produkt_nr"].isna()].groupby("stand"):
        assert len(gruppen) >= 70, stand
        assert (gruppen["aufgabe"].fillna("") != "").mean() > 0.95, stand
    schule = s[(s["stand"] == "HH 2027/2028") & (s["teilplan_nr"] == "0301") & s["produkt_nr"].isna()].iloc[0]
    assert schule["rechtsgrundlage"] == "Schulgesetz NRW"


def test_investitionen_aus_allen_plaenen():
    i = lies("investitionen")
    assert {"HH 2016/2017", "HH 2018", "HH 2019", "HH 2020/2021", "HH 2022", "HH 2023/2024", "HH 2025/2026",
            "HH 2027/2028"} <= set(i["stand"])
    # HH 2027/2028, Band 1, S. 374: Computertechnologie an Schulen, Plan 2027
    ct = i[(i["stand"] == "HH 2027/2028") & (i["massnahme_nr"] == "4010-0301-0-0972") & (i["jahr"] == 2027)
           & (i["art"] == "Ansatz")]
    assert ct["betrag_eur"].item() == 2_442_421 and ct["bisher_bereitgestellt_eur"].item() == 14_830_135


def test_erlaeuterungen_nennen_ausweisgebuehren():
    e = lies("erlaeuterungen")
    b = e[(e["stand"] == "HH 2027/2028") & (e["teilplan_nr"] == "0207") & (e["zeile_nr"] == 4)]
    assert b["text"].str.contains("Reisepässen").any()


def test_einzelposten_ergeben_die_gedruckte_summe():
    # HH 2027/2028, Band 1, S. 596/597: Tabelle über einen Seitenumbruch mit mehrzeiligen Bezeichnungen
    p = lies("posten")
    kita = p[(p["stand"] == "HH 2027/2028") & (p["teilplan_nr"] == "0603") & (p["zeile_nr"] == 15)]
    assert kita.groupby("jahr")["betrag_eur"].sum().to_dict() == {
        2025: 505_967_602, 2026: 497_175_821, 2027: 516_461_366, 2028: 526_520_829}


def test_tabellen_in_erlaeuterungen_haben_ganze_zeilen():
    e = lies("erlaeuterungen")
    text = e[(e["stand"] == "HH 2027/2028") & (e["teilplan_nr"] == "0603") & (e["zeile_nr"] == 15)]["text"].item()
    assert "Zuschuss bilinguale Kitas | 0 (kein Trägerantrag auf Förderung) | 144.000 | 125.000 | 120.000" in text.splitlines()


def test_investitionen_ohne_doppelte_zeilen():
    df = lies("investitionen")
    assert not df.drop(columns="bisher_bereitgestellt_eur").duplicated().any()
