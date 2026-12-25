"""Liest die Teilergebnispläne aus den PDF-Haushaltsplänen der Stadt Köln (ab Haushalt 2019).

Die PDFs werden mit `pdftotext -layout` (Poppler) in Text mit erhaltenem Spaltenlayout umgewandelt. Jede Seite mit
der Überschrift "Teilergebnisplan" enthält eine Tabelle mit den Zeilen 1 bis 29 des NKF-Musters und sechs oder
sieben Jahresspalten (Ergebnis des Vorvorjahres, Plan, Mittelfristplanung). Jede Tabelle wird gegen ihre eigenen
Summenzeilen geprüft; passt eine Summe nicht, bricht das Einlesen ab, statt falsche Zahlen zu liefern.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from .config import ZEILEN, AUFWAND_ZEILEN, ERTRAG_ZEILEN

# Ein Punkt am Ende kommt als Tippfehler im PDF vor ("184.099.450."); die Summenprüfung sichert den Wert ab.
ZAHL = re.compile(r"^-?\d{1,3}(?:\.\d{3})*\.?$")
JAHR = re.compile(r"\b(20\d\d)\b")
ZEILE = re.compile(r"^\s*(\d{1,2})\s+(?:\+/-|[+\-=])?\s*(.*)$")
# Summenzeilen und wie sie sich aus den Einzelzeilen ergeben: (Ziel, [(Zeile, Vorzeichen), …])
SUMMEN = (
    (10, [(z, 1) for z in range(1, 10)]),
    (17, [(z, 1) for z in range(11, 17)]),
    (18, [(10, 1), (17, -1)]),
    (21, [(19, 1), (20, -1)]),
    (22, [(18, 1), (21, 1)]),
    (25, [(23, 1), (24, -1)]),
    (26, [(22, 1), (25, 1)]),
    (29, [(26, 1), (27, 1), (28, -1)]),
)
TOLERANZ = 3  # Euro; die Stadt rundet jede Zeile einzeln auf ganze Euro


class PdfFehler(ValueError):
    pass


@dataclass
class Tabelle:
    seite: int
    art: str  # "produkt" oder "amt"
    kopf: dict[str, str]
    spalten: list[tuple[int, str]]  # (Jahr, Typ)
    zeilen: dict[int, list[int]] = field(default_factory=dict)
    hinweise: list[str] = field(default_factory=list)


def text_aus_pdf(pdf: Path, ziel: Path) -> Path:
    """Wandelt ein PDF mit pdftotext -layout in Text um (Seiten durch Formfeed getrennt)."""
    if ziel.exists() and ziel.stat().st_mtime >= pdf.stat().st_mtime:
        return ziel
    if not shutil.which("pdftotext"):
        raise RuntimeError("pdftotext fehlt: unter macOS `brew install poppler`, unter Debian/Ubuntu `apt install poppler-utils`")
    ziel.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["pdftotext", "-layout", str(pdf), str(ziel)], check=True)
    return ziel


def zahl(text: str) -> int:
    return int(text.rstrip(".").replace(".", ""))


def _spalten(zeilen: list[str]) -> list[tuple[int, str]]:
    """Findet die Jahresspalten und ob sie Ist oder Plan sind.

    Zwei Formen kommen vor:
      "Ergebnis 2017   Plan 2018   Plan 2019 …" bzw. "Vorl.Ergebnis2021  Plan 2022 …" (bis HH 2023/2024)
      "Ergebnis   Plan   Mittelfristplanung" und darunter "2023  2024  2025 …" (ab HH 2025/2026)
    """
    for i, zeile in enumerate(zeilen[:16]):
        jahre = JAHR.findall(zeile)
        if len(jahre) < 5:
            continue
        stuecke = re.split(r"(20\d\d)", zeile)
        if re.search(r"Ergebnis|Plan", zeile):
            spalten = []
            for vorher, jahr in zip(stuecke[0::2], stuecke[1::2]):
                if "Ergebnis" in vorher:
                    typ = "Ist (vorläufig)" if "Vorl" in vorher else "Ist"
                elif "Plan" in vorher or "Ansatz" in vorher:
                    typ = "Plan"
                else:
                    raise PdfFehler(f"Spaltenkopf nicht erkannt: {zeile.strip()!r}")
                spalten.append((int(jahr), typ))
            return spalten
        # Neue Form: Jahre ohne Beschriftung; die Zeile(n) darüber nennen Ergebnis / Plan / Mittelfristplanung
        oben = " ".join(zeilen[max(0, i - 3) : i])
        if not re.search(r"Ergebnis\s+Plan", oben):
            raise PdfFehler(f"Jahreszeile ohne erkennbaren Kopf: {zeile.strip()!r}")
        return [(int(j), "Ist" if k == 0 else "Plan") for k, j in enumerate(jahre)]
    raise PdfFehler("Keine Jahreszeile gefunden")


def _kopf(zeilen: list[str], art: str) -> dict[str, str]:
    kopf: dict[str, str] = {}
    for i, zeile in enumerate(zeilen[:8]):
        z = zeile.strip()
        if m := re.match(r"Produktbereich:?\s+(\d{2})\s+(.+)$", z):
            kopf["produktbereich_nr"], kopf["produktbereich"] = m.group(1), m.group(2).strip()
        elif art == "produktbereich" and (m := re.match(r"(\d{2})\s{3,}(\S.+)$", z)):  # bis 2023/2024 ohne Beschriftung
            kopf["produktbereich_nr"], kopf["produktbereich"] = m.group(1), m.group(2).strip()
        elif m := re.match(r"Produktgruppe:?\s+(\d{4})\s+(.+)$", z):
            kopf["teilplan_nr"], kopf["teilplan"] = m.group(1), m.group(2).strip()
        elif m := re.match(r"Dezernat:\s+(\S+)\s+(.+)$", z):  # ab 2025: "Dezernat: OB Oberbürgermeister"
            kopf["dezernat"] = m.group(1)
        elif m := re.match(r"Amt:\s+(\S+)\s+(.+)$", z):
            kopf["amt_nr"], kopf["amt"] = m.group(1), m.group(2).strip()
        elif m := re.match(r"Dezernat\s+(\S+)$", z):  # bis 2023/2024: "Dezernat OB", darunter "Amt 01" und der Name
            kopf["dezernat"] = m.group(1)
        elif z == "Dezernate":
            kopf["dezernat"] = "Dezernate"
        elif m := re.match(r"Amt\s+(\S+)$", z):
            kopf["amt_nr"] = m.group(1)
            kopf["amt"] = zeilen[i + 1].strip()
    noetig = {"produkt": ("produktbereich_nr", "teilplan_nr"), "produktbereich": ("produktbereich_nr",)}.get(
        art, ("dezernat", "amt_nr")
    )
    if not all(k in kopf for k in noetig):
        raise PdfFehler(f"Kopf unvollständig ({art}): {kopf} aus {[z.strip() for z in zeilen[:8]]}")
    return kopf


def _werte(zeile: str, anzahl: int) -> list[int] | None:
    teile = zeile.split()
    if len(teile) < anzahl or not all(ZAHL.match(t) for t in teile[-anzahl:]):
        return None
    return [zahl(t) for t in teile[-anzahl:]]


def lies_seite(text: str, seite: int, arten: frozenset[str]) -> Tabelle | None:
    zeilen = [z for z in text.splitlines() if z.strip()]
    if not zeilen:
        return None
    titel = re.sub(r"\s+", " ", " ".join(zeilen[:2]))
    if "Teilergebnisplan" in titel:
        rest = titel.split("Teilergebnisplan", 1)[1]
    elif "Produktbereichssummen" in titel and any(re.match(r"\s*11\s.*Personalaufwendungen", z) for z in zeilen):
        rest = "Produktbereichssummen"  # bis 2023/2024 ohne das Wort "Teilergebnisplan" im Titel
    else:
        return None
    if "Amtssummen" in rest:
        art = "amt"
    elif "Produktbereichssummen" in rest:  # nur zur Kontrolle der eingelesenen Produktgruppen
        art = "produktbereich"
    elif "summen" in rest:  # Dezernats- und Bezirkssummen
        return None
    else:
        art = "produkt"
    if art not in arten:
        return None
    tabelle = Tabelle(seite=seite, art=art, kopf=_kopf(zeilen, art), spalten=_spalten(zeilen))
    n = len(tabelle.spalten)
    for zeile in zeilen:
        m = ZEILE.match(zeile)
        if not m or int(m.group(1)) > 29:
            continue
        werte = _werte(zeile, n)
        nr = int(m.group(1))
        if werte is None or nr in tabelle.zeilen:
            continue
        tabelle.zeilen[nr] = werte
    if art == "produktbereich" and not {27, 28, 29} & set(tabelle.zeilen) - {27}:
        # Kontrollseiten: Zeilen 28/29 sind dort teils leer gedruckt; für die Kontrolle reicht Zeile 26.
        tabelle.zeilen.setdefault(27, [0] * n)
        tabelle.zeilen[28] = [0] * n
        tabelle.zeilen[29] = [a + b for a, b in zip(tabelle.zeilen[26], tabelle.zeilen[27])]
    fehlen = sorted(set(range(1, 30)) - set(tabelle.zeilen))
    if fehlen:
        raise PdfFehler(f"Seite {seite}: Zeilen fehlen {fehlen} ({tabelle.kopf})")
    pruefe(tabelle)
    return tabelle


# Jahresergebnis (29) direkt aus den Einzelzeilen: so lässt sich ein Druckfehler in einer Zwischensumme erkennen.
GESAMT = [(z, 1) for z in range(1, 10)] + [(z, -1) for z in range(11, 17)] + [(19, 1), (20, -1), (23, 1), (24, -1), (27, 1), (28, -1)]


def pruefe(t: Tabelle) -> None:
    """Prüft alle Summenzeilen. Passt eine Zwischensumme nicht, das Jahresergebnis aber schon, ist die Zwischensumme
    im PDF falsch gedruckt: Das wird als Hinweis vermerkt. Passt auch das Jahresergebnis nicht, bricht das Einlesen ab."""
    for k, (jahr, _) in enumerate(t.spalten):
        gesamt_ok = abs(t.zeilen[29][k] - sum(v * t.zeilen[z][k] for z, v in GESAMT)) <= 2 * TOLERANZ
        for ziel, teile in SUMMEN:
            soll = t.zeilen[ziel][k]
            ist = sum(v * t.zeilen[z][k] for z, v in teile)
            if abs(soll - ist) <= TOLERANZ or (ziel == 29 and gesamt_ok):
                continue
            text = f"Seite {t.seite}, {t.kopf}: Zeile {ziel} im Jahr {jahr} ist {soll:,}, die Einzelzeilen ergeben {ist:,}"
            if not gesamt_ok:
                raise PdfFehler(text)
            t.hinweise.append(text + " (Jahresergebnis stimmt, Druckfehler in der Zwischensumme)")


def lies_text(pfad: Path, arten: frozenset[str]) -> list[Tabelle]:
    seiten = pfad.read_text(encoding="utf-8").split("\f")
    tabellen = []
    for i, text in enumerate(seiten, start=1):
        tabelle = lies_seite(text, i, arten)
        if tabelle:
            tabellen.append(tabelle)
    return tabellen


def als_tabelle(tabellen: list[Tabelle], stand: str, art: str) -> pd.DataFrame:
    """Langes Format wie aus den CSVs: positive Beträge für Erträge und Aufwendungen, Zeile 27 = intern netto."""
    zeilen = []
    for t in tabellen:
        if t.art != art:
            continue
        for k, (jahr, typ) in enumerate(t.spalten):
            werte = {nr: w[k] for nr, w in t.zeilen.items()}
            werte[27] = werte[28] - werte[27]  # Aufwand minus Ertrag aus internen Leistungen
            for nr, name in ZEILEN.items():
                betrag = werte[nr]
                if betrag == 0:
                    continue
                art_ = "Ertrag" if nr in ERTRAG_ZEILEN else "Aufwand" if nr in AUFWAND_ZEILEN else "Intern"
                zeilen.append({**t.kopf, "stand": stand, "zeile_nr": nr, "zeile": name, "art": art_,
                               "jahr": jahr, "typ": typ, "betrag_eur": float(betrag), "seite": t.seite})
    return pd.DataFrame(zeilen)


def gesamtergebnis(pfad: Path) -> list[tuple[int, str, int]]:
    """Jahresergebnis (Zeile 26) aus dem Gesamtergebnisplan eines Bandes, zur Kontrolle der Summe der Teilpläne."""
    for text in pfad.read_text(encoding="utf-8").split("\f"):
        zeilen = [z for z in text.splitlines() if z.strip()]
        if not zeilen or re.search("Teilergebnisplan|Produktbereichssummen|Teilfinanzplan", " ".join(zeilen[:2])):
            continue
        ergebnis = [z for z in zeilen if re.match(r"\s*26\s+=\s+Jahresergebnis\s*\(22 und 25\)", z)]
        jahreszeile = [z for z in zeilen[:14] if len(JAHR.findall(z)) >= 5]
        if not ergebnis or not jahreszeile:
            continue
        jahre = [int(j) for j in JAHR.findall(jahreszeile[0])]
        werte = _werte(ergebnis[0], len(jahre))
        if werte:
            return list(zip(jahre, ["Ist" if k == 0 else "Plan" for k in range(len(jahre))], werte))
    return []
