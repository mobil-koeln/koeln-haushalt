"""Quellen, Pfade und feste Zuordnungen."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / ".cache"
DATA = ROOT / "data"

USER_AGENT = "koeln-haushalt (open data research; https://github.com/mobil-koeln/koeln-haushalt)"
FILES_URL = "https://www.offenedaten-koeln.de/sites/default/files/distribution/"
LICENSE = "Datenlizenz Deutschland – Zero – Version 2.0"


@dataclass(frozen=True)
class Ausgabe:
    """Eine veröffentlichte Fassung des Haushaltsplans mit ihren CSV-Dateien."""

    stand: str  # Name der Fassung, z. B. "HH 2018"
    seite: str  # Datensatzseite im Portal
    ergebnisplan: str  # Teilergebnispläne je Produktbereich und Teilplan
    aemter: str  # Teilergebnispläne je Dezernat und Amt
    investitionen: str  # Investitionsmaßnahmen über der Wertgrenze

    def dateien(self) -> dict[str, str]:
        return {"ergebnisplan": self.ergebnisplan, "aemter": self.aemter, "investitionen": self.investitionen}


# Die Dateinamen sind im Portal doppelt URL-kodiert ("%25C3%259F" für "ß"); so werden sie auch abgerufen.
AUSGABEN = (
    Ausgabe(
        stand="HH 2016/2017",
        seite="https://www.offenedaten-koeln.de/dataset/haushaltsplan-2016-2017-stadt-koeln",
        ergebnisplan="Koeln_HH_NKFStruktur.csv",
        aemter="Koeln_HH_Orgastruktur.csv",
        investitionen="Koeln_HH_Ma%25C3%259Fnahmen_%25C3%25BCber_Wertgrenze.csv",
    ),
    Ausgabe(
        stand="HH 2018",
        seite="https://www.offenedaten-koeln.de/dataset/haushaltsplan-koeln-2018",
        ergebnisplan="Koeln_HH_NKFStruktur_1.csv",
        aemter="Koeln_HH_Orgastruktur_1.csv",
        investitionen="Koeln_HH_Ma%25C3%259Fnahmen_%25C3%25BCber_Wertgrenze_1.csv",
    ),
)

# Zeilen des NKF-Teilergebnisplans (Muster NRW). Erträge stehen in den CSV-Rohdaten mit negativem Vorzeichen.
# Summenzeilen (10, 17, 18, 21, 22, 25, 26, 29) werden nicht gespeichert, sondern beim PDF-Einlesen geprüft.
ZEILEN = {
    1: "Steuern und ähnliche Abgaben",
    2: "Zuwendungen und allg. Umlagen",
    3: "sonstige Transfererträge",
    4: "öffentl.rechtl. Leistungsentgelte",
    5: "privatrechtl. Leistungsentgelte",
    6: "Kostenerstattungen und Umlagen",
    7: "sonstige ordentliche Erträge",
    8: "aktivierte Eigenleistungen",
    9: "Bestandsveränderungen",
    11: "Personalaufwendungen",
    12: "Versorgungsaufwendungen",
    13: "Aufwendungen für Sach- und Dienstleistungen",
    14: "Bilanzielle Abschreibungen",
    15: "Transferaufwendungen",
    16: "sonstige ordentl. Aufwendungen",
    19: "Finanzerträge",
    20: "Zinsen und sonst. Finanzaufwendungen",
    23: "außerordentliche Erträge",
    24: "außerordentliche Aufwendungen",
    27: "Interne Leistungsbeziehung (Aufwand / (-) Ertrag)",
}
ERTRAG_ZEILEN = frozenset({1, 2, 3, 4, 5, 6, 7, 8, 9, 19, 23})
AUFWAND_ZEILEN = frozenset({11, 12, 13, 14, 15, 16, 20, 24})
INTERN_ZEILEN = frozenset({27})

# Zeilen des Teilfinanzplans B (Investitionen), wie sie in der Finanzrechnung der Stadt beschriftet sind.
INVEST_ZEILEN = {
    1: ("Einzahlungen aus Investitionszuwendungen", "Einzahlung"),
    2: ("Einzahlungen aus der Veräußerung von Sachanlagen", "Einzahlung"),
    3: ("Auszahlungen für den Erwerb von Grundstücken und Gebäuden", "Auszahlung"),
    4: ("Auszahlungen für Baumaßnahmen", "Auszahlung"),
    5: ("Auszahlungen für den Erwerb von beweglichem Anlagevermögen", "Auszahlung"),
}
INVEST_ART = {"PLAN": "Ansatz", "VE": "Verpflichtungsermächtigung"}


# ---------------------------------------------------------------------------- PDF-Haushaltspläne ab 2019
# Ab dem Haushalt 2019 gibt es keine CSVs mehr, nur die gedruckten Haushaltspläne als PDF.
# "produkt": Teilergebnispläne je Produktgruppe, "amt": Teilergebnispläne je Amt (Amtssummen),
# "ziele": Band 3 mit Aufgaben, Zielen, Produkten und Kennzahlen je Produktgruppe.
PDF_URL = "https://www.stadt-koeln.de/mediaasset/content/pdf20/"
PDF_SEITE = "https://www.stadt-koeln.de/artikel/60791/index.html"


@dataclass(frozen=True)
class PdfBand:
    stand: str
    datei: str  # Pfad unter PDF_URL
    inhalt: frozenset[str]

    @property
    def name(self) -> str:
        return self.datei.replace("/", "_")


PDF_BAENDE = (
    PdfBand("HH 2019", "hpl_2019_band_1_final.pdf", frozenset({"produkt"})),
    PdfBand("HH 2019", "hpl_2019_band_2_final.pdf", frozenset({"amt"})),
    PdfBand("HH 2020/2021", "haushaltsplan_2020-2021_band_1.pdf", frozenset({"produkt"})),
    PdfBand("HH 2020/2021", "haushaltsplan_2020-2021_band_2.pdf", frozenset({"amt"})),
    PdfBand("HH 2022", "2022/1_hpl_2022_band1_final_nach_bezr.pdf", frozenset({"produkt"})),
    PdfBand("HH 2022", "2022/2_hpl_2022_band2.pdf", frozenset({"amt"})),
    PdfBand("HH 2023/2024", "2022/haushaltsplan_2023_2023_band_1_produktbereiche_01-06_neu.pdf", frozenset({"produkt"})),
    PdfBand("HH 2023/2024", "2022/band_1_produktbereiche_07-18.pdf", frozenset({"produkt"})),
    PdfBand("HH 2023/2024", "2022/band_2.pdf", frozenset({"amt"})),
    PdfBand("HH 2025/2026", "1_hpl_2025_2026_band_1_teil_1.pdf", frozenset({"produkt"})),
    PdfBand("HH 2025/2026", "2_hpl_2025_2026_band_1_teil_2.pdf", frozenset({"produkt", "amt"})),
    PdfBand("HH 2027/2028", "hpl__band_1_final.pdf", frozenset({"produkt", "amt"})),
    PdfBand("HH 2020/2021", "haushaltsplan_2020-2021_band_3.pdf", frozenset({"ziele"})),
    PdfBand("HH 2022", "2022/3_hpl_2022_band3.pdf", frozenset({"ziele"})),
    PdfBand("HH 2023/2024", "2022/band_3.pdf", frozenset({"ziele"})),
    PdfBand("HH 2025/2026", "4_hpl_2025_2026_band_3.pdf", frozenset({"ziele"})),
    PdfBand("HH 2027/2028", "hpl_band_3_2027_2028_final.pdf", frozenset({"ziele"})),
)
