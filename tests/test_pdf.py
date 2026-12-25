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


def test_erlaeuterung_posten_mit_umbruch():
    from koeln_haushalt.finanzplan import _posten

    roh = [
        " (Angaben in €)                              2027                   2028",
        " Gewerbesteuer                           1.816.824.000          1.853.160.480",
        " Gemeindeanteil an der",
        "                                           786.025.721            817.466.749",
        " Einkommensteuer",
        " Steuer auf sexuelle Vergnügungen              780.000                780.000",
        " Kompensationszahlungen",
        " Familienleistungsausgleich und             76.851.151             78.003.918",
        " Steuervereinfachungsgesetz",
        " Auf Basis der aktuellen Aufkommensentwicklung im Jahr 2026 sowie unter Berücksichtigung der Ergebnisse der Oktober-",
    ]
    werte = {(p["posten"], p["jahr"]): p["wert"] for p in _posten(roh, "HH 2027/2028")}
    assert werte[("Gewerbesteuer", 2027)] == 1_816_824_000
    assert werte[("Gemeindeanteil an der Einkommensteuer", 2028)] == 817_466_749
    assert werte[("Steuer auf sexuelle Vergnügungen", 2027)] == 780_000
    assert werte[("Kompensationszahlungen Familienleistungsausgleich und Steuervereinfachungsgesetz", 2027)] == 76_851_151
    assert all(p["typ"] == "Plan" for p in _posten(roh, "HH 2027/2028"))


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
