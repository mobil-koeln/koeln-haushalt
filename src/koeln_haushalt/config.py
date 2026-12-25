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

# Zeilen des NKF-Teilergebnisplans (Muster NRW). Erträge stehen in den Rohdaten mit negativem Vorzeichen.
ERTRAG_ZEILEN = frozenset({1, 2, 3, 4, 5, 6, 7, 8, 19})
AUFWAND_ZEILEN = frozenset({11, 12, 13, 14, 15, 16, 20})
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
