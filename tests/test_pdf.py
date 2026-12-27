import pytest

from koeln_haushalt import pdf

ALT = """Haushaltsplan 2019                                                         Teilergebnisplan
                                                                               (Angaben in Euro)
Produktbereich                    01                Innere Verwaltung
Produktgruppe                     0101              Politische Gremien
Verantwortliche/r Dezernent/-in   Frau OB Reker
                                                      Ergebnis 2017         Plan 2018           Plan 2019        Plan 2020       Plan 2021        Plan 2022
{zeilen}
"""

NEU = """Haushaltsplan 2027/2028                                                   Teilergebnisplan Amtssummen
                                                                                   Angaben in Euro
Dezernat:                                       IX   Sicherheit, Ordnung und Recht
Amt:                                            37   Berufsfeuerwehr
                                                                  Ergebnis                         Plan                    Mittelfristplanung
Ertrags- und Aufwandsarten
                                                                     2025            2026              2027            2028           2029             2030              2031
{zeilen}
"""


def zeilen(n: int, aufwand: int = 900, druckfehler: str | None = None) -> str:
    """Eine stimmige Tabelle: 1.000 Steuern, `aufwand` Personal, 50 interne Aufwendungen, sonst 0."""
    w = {z: 0 for z in range(1, 30)}
    w[1], w[11], w[28] = 1000, aufwand, 50
    w[10], w[17] = 1000, aufwand
    w[18] = w[22] = w[26] = 1000 - aufwand
    w[29] = w[26] - 50
    text = []
    for z in range(1, 30):
        werte = [f"{w[z]:,}".replace(",", ".") for _ in range(n)]
        if druckfehler and z == 26:
            werte[1] = druckfehler
        if z == 26:  # Beschriftung umbrochen wie in den PDFs ab 2025
            text.append("          Jahresergebnis vor interner Leistungsverrechnung (22 und")
            text.append(f" {z}   =     " + "   ".join(werte))
            text.append("          25)")
        else:
            text.append(f" {z}   +   Zeile {z}       " + "   ".join(werte))
    return "\n".join(text)


def test_alte_form_mit_ergebnis_im_kopf():
    t = pdf.lies_seite(ALT.format(zeilen=zeilen(6)), 64, frozenset({"produkt"}))
    assert t.kopf == {"produktbereich_nr": "01", "produktbereich": "Innere Verwaltung", "teilplan_nr": "0101",
                      "teilplan": "Politische Gremien"}
    assert t.spalten[0] == (2017, "Ist") and t.spalten[-1] == (2022, "Plan")
    df = pdf.als_tabelle([t], "HH 2019", "produkt")
    steuern = df[(df["zeile_nr"] == 1) & (df["jahr"] == 2017)].iloc[0]
    assert steuern["art"] == "Ertrag" and steuern["betrag_eur"] == 1000
    intern = df[df["zeile_nr"] == 27]
    assert set(intern["betrag_eur"]) == {50} and set(intern["art"]) == {"Intern"}


def test_neue_form_jahre_ohne_beschriftung():
    t = pdf.lies_seite(NEU.format(zeilen=zeilen(7, aufwand=1_234_567)), 1502, frozenset({"amt"}))
    assert t.kopf == {"dezernat": "IX", "amt_nr": "37", "amt": "Berufsfeuerwehr"}
    assert t.spalten == [(2025, "Ist")] + [(j, "Plan") for j in range(2026, 2032)]
    assert t.zeilen[11][0] == 1_234_567


def test_vorlaeufiges_ergebnis():
    text = ALT.format(zeilen=zeilen(7)).replace(
        "Ergebnis 2017         Plan 2018           Plan 2019        Plan 2020       Plan 2021        Plan 2022",
        "Vorl.Ergebnis2021   Plan 2022        Plan 2023          Plan 2024       Plan 2025       Plan 2026          Plan 2027",
    )
    t = pdf.lies_seite(text, 44, frozenset({"produkt"}))
    assert t.spalten[0] == (2021, "Ist (vorläufig)")


def test_falsche_summe_bricht_ab():
    text = ALT.format(zeilen=zeilen(6)).replace(" 11   +   Zeile 11       900", " 11   +   Zeile 11       1.900", 1)
    with pytest.raises(pdf.PdfFehler, match="Zeile 17"):
        pdf.lies_seite(text, 64, frozenset({"produkt"}))


def test_druckfehler_in_zwischensumme_wird_vermerkt():
    t = pdf.lies_seite(NEU.format(zeilen=zeilen(7, druckfehler="12.345")), 1502, frozenset({"amt"}))
    assert len(t.hinweise) == 1 and "Zeile 26 im Jahr 2026" in t.hinweise[0]


def test_punkt_am_ende_der_zahl():
    assert pdf.zahl("184.099.450.") == 184_099_450
    assert pdf._werte("11 - Personal   1.000   184.099.450.", 2) == [1000, 184_099_450]


def test_andere_seiten_werden_uebersprungen():
    assert pdf.lies_seite("Haushaltsplan 2019   Teilfinanzplan\n 1 Steuern  0", 1, frozenset({"produkt"})) is None
    assert pdf.lies_seite(ALT.format(zeilen=zeilen(6)), 1, frozenset({"amt"})) is None


def test_posten_aus_tabelle_mit_seitenumbruch_und_einheit():
    from koeln_haushalt.finanzplan import _posten

    zeilen = [
        "Es wurden folgende Zuschüsse gewährt (Angaben in €):",
        ["", "Ergebnis 2025", "Plan 2026", "Plan 2027"],
        ["Betriebskosten Kitas", "442.941.109", "420.580.014", "438.478.275"],
        ["603", "Zuschuss Beratungsstellen *, **", "10.000", "20.000", "30.000"],  # eigene Spalte für die Nummer
        ["Zuschuss bilinguale Kitas", "0 (kein Trägerantrag auf Förderung)", "144.000", "125.000"],
        "Unterhaltung der Bauwerke (in Mio. €):",
        ["", "vorl. Ergebnis 2025", "Planwert 2026", "2027"],
        ["Brücken", "2,4", "4,9", "6,7"],
    ]
    werte = {(p["posten"], p["jahr"]): (p["wert"], p["typ"]) for p in _posten(zeilen, "HH 2027/2028")}
    assert werte[("Betriebskosten Kitas", 2025)] == (442_941_109, "Ist")
    assert werte[("Betriebskosten Kitas", 2026)] == (420_580_014, "Plan")
    assert werte[("603 Zuschuss Beratungsstellen", 2027)] == (30_000, "Plan")
    assert werte[("Zuschuss bilinguale Kitas", 2025)] == (0, "Ist")
    assert werte[("Brücken", 2025)] == (2_400_000, "Ist (vorläufig)")
    assert werte[("Brücken", 2027)] == (6_700_000, "Plan")


def test_tabellenzeilen_aus_zellen():
    from koeln_haushalt.tabellen import Zelle, _tabelle, _zusammenfuehren, kopf_aus_text, verbinde

    def reihe(top, bottom, *texte):
        return [Zelle(100 * i, top, 100 * i + 95, bottom, t) for i, t in enumerate(texte) if t]

    zellen = [
        *reihe(0, 10, "", "Ergebnis", "Plan", "Plan"), *reihe(10, 20, "", "2025", "2026", "2027"),
        *reihe(20, 30, "Zuschuss zur"), *reihe(30, 40, "Miete"),  # Bezeichnung in zwei Teilzellen, Werte darüber verbunden
        *[Zelle(100 * i, 20, 100 * i + 95, 40, t) for i, t in ((1, "1.000"), (2, "2.000"), (3, "3.000"))],
        *reihe(40, 50, "Summe", "1.000", "2.000", "3.000"),
    ]
    zeilen, _ = _tabelle(zellen)
    assert _zusammenfuehren([z for _, z in zeilen]) == [
        ["", "Ergebnis 2025", "Plan 2026", "Plan 2027"], ["Zuschuss zur Miete", "1.000", "2.000", "3.000"],
        ["Summe", "1.000", "2.000", "3.000"]]
    assert kopf_aus_text("Vorl. Ergebnis 2021 Plan 2022 Plan 2023") == ["", "Vorl. Ergebnis 2021", "Plan 2022", "Plan 2023"]
    assert kopf_aus_text("Im Plan 2022 und Plan 2023 steigt der Ansatz") is None
    assert verbinde(["Zuwendun-", "gen"]) == "Zuwendungen"
    assert verbinde(["Hoch-", "und Tiefbau"]) == "Hoch- und Tiefbau"


def test_band3_kennzahlen_nach_spaltenlage(tmp_path):
    from koeln_haushalt.steckbrief import lies_band, tabellen

    seite = "\n".join([
        "Haushaltsplan 2020/2021",
        "Produktbereich                    03     Schulträgeraufgaben",
        "Produktgruppe                     0301 Schulträgeraufgaben",
        "Produkt                           030110 - Grundschulen",
        "Produktbeschreibung               Die Stadt sichert den Schulbetrieb",
        "                                  an allen Grundschulen.",
        "Leistungs-/ Zielerreichungskennzahl" + " " * 60 + "Ist 2017        Ist 2018       Plan 2019       Plan 2020       Plan 2021",
        "Grundschulen" + " " * 115 + "141,00          141,00          141,00",
        "Anteil der Einsätze, bei denen nach 9,5 Minuten mindestens 10",
        " " * 98 + "70,82           71,36           90,00           90,00           90,00",
        "Einsatzkräfte vor Ort waren, in %",
    ])
    pfad = tmp_path / "band3.txt"
    pfad.write_text(seite, encoding="utf-8")
    steck, werte = tabellen(lies_band(pfad))
    assert steck.iloc[0]["beschreibung"] == "Die Stadt sichert den Schulbetrieb an allen Grundschulen."
    g = werte[werte["schluessel"] == "Grundschulen"].set_index("jahr")
    assert list(g.index) == [2019, 2020, 2021] and g.loc[2019, "typ"] == "Plan"
    a = werte[werte["kennzahl"].str.startswith("Anteil")]
    assert a["kennzahl"].iloc[0].endswith("Einsatzkräfte vor Ort waren, in %")
    assert a.set_index("jahr").loc[2017, "wert"] == 70.82 and a.set_index("jahr").loc[2017, "typ"] == "Ist"
