"""Liest Band 3 der Haushaltspläne: Aufgaben, Ziele, Produkte und Kennzahlen je Produktgruppe.

Band 3 beschreibt jede Produktgruppe auf einer Seite (Aufgabe, Zielgruppe, Rechtsgrundlage, Ziele, Ergebnis,
Kennzahlen) und jedes Produkt darin auf einer eigenen Seite (Beschreibung, verantwortliches Amt, Kosten und
Leistungen, Kennzahlen wie Zahl der Schulen oder Schüler*innen). Das Layout hat sich zwischen den Plänen geändert;
die Werte werden deshalb über ihre horizontale Lage den Jahresspalten zugeordnet, nicht über ihre Reihenfolge.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

TEXTFELDER = {
    "Aufgabenbeschreibung": "aufgabe",
    "Zielgruppe": "zielgruppe",
    "Rechtsgrundlage": "rechtsgrundlage",
    "Wirkungsziel": "ziele",
    "Produktbeschreibung": "beschreibung",
    "Verantwortliches Amt": "amt",
    "Verantwortliche/r Dezernent/in": "dezernent",
}
LABEL = re.compile(r"^(" + "|".join(re.escape(k) for k in TEXTFELDER) + r")[^\s]*(?:\s\S+)*?(?=\s{2,}|$)")
KOPF_PB = re.compile(r"^Produktbereich:?\s+(\d{2})\s+(.+)$")
KOPF_PG = re.compile(r"^Produktgruppe:?\s+(\d{4})\s*(?:-\s*)?(.*)$")
KOPF_PRODUKT = re.compile(r"^Produkt:?\s+(\d{6})\s*(?:-\s*)?(.*)$")
JAHR = re.compile(r"((?:Vorl\.\s*)?(?:Ist|Plan|Ergebnis)?\s*)(20\d\d)\b")
WERT = re.compile(r"(?<![\w.,])-?\d{1,3}(?:\.\d{3})*(?:,\d+)?%?(?![\w.,])")
ERGEBNIS_KOPF = re.compile(r"^(Ergebnisrechnung|Ergebnis Produkt)")
KENNZAHL_KOPF = re.compile(r"^(Wirkungsorientierte Kennzahlen|Leistungs-/\s*Zielerreichungskennzahl|Kennzahl)")
ENDE = re.compile(r"^(Nachhaltigkeitshaushalt|Die abgebildeten|Haushaltsplan 20)")


@dataclass
class Eintrag:
    """Eine Produktgruppe (produkt_nr leer) oder ein Produkt aus einem Band 3."""

    stand: str
    produktbereich_nr: str
    teilplan_nr: str
    teilplan: str
    produkt_nr: str = ""
    produkt: str = ""
    texte: dict[str, str] = field(default_factory=dict)
    werte: list[dict] = field(default_factory=list)


def zahl(text: str) -> float:
    return float(text.rstrip("%").replace(".", "").replace(",", "."))


def _stand(seite: str) -> str | None:
    m = re.search(r"Haushaltsplan\s+(20\d\d(?:/20\d\d)?)", seite[:400])
    return f"HH {m.group(1)}" if m else None


def _spalten(zeile: str, darueber: str, erstes_planjahr: int, mindestens: int = 3) -> list[tuple[int, int, str]] | None:
    """Jahresspalten einer Kopfzeile als (rechter Rand, Jahr, Typ)."""
    treffer = list(JAHR.finditer(zeile))
    if len(treffer) < mindestens:
        return None
    spalten = []
    for m in treffer:
        jahr, label = int(m.group(2)), m.group(1)
        if "Vorl" in label:
            typ = "Ist (vorläufig)"
        elif "Ist" in label:
            typ = "Ist"
        elif "Plan" in label:
            typ = "Plan"
        else:  # neues Layout: "Ergebnis" und "Plan" stehen in der Zeile darüber
            typ = "Ist" if jahr <= erstes_planjahr - 2 else "Plan"
        spalten.append((m.end(), jahr, typ))
    return spalten


def _werte(zeile: str, spalten: list[tuple[int, int, str]]) -> tuple[str, dict[int, float]]:
    """Trennt eine Tabellenzeile in Bezeichnung und Werte je Jahr."""
    raender = [s[0] for s in spalten]
    abstand = min(b - a for a, b in zip(raender, raender[1:], strict=False)) if len(raender) > 1 else 15
    werte: dict[int, float] = {}
    beginn = len(zeile)
    for m in WERT.finditer(zeile):
        if m.end() < raender[0] - abstand:
            continue  # Zahl gehört zur Bezeichnung, z. B. "mindestens 10"
        naechste = min(range(len(spalten)), key=lambda i: abs(raender[i] - m.end()))
        if abs(raender[naechste] - m.end()) > abstand * 0.75:
            continue
        werte[spalten[naechste][1]] = zahl(m.group())
        beginn = min(beginn, m.start())
    text = zeile[:beginn] if werte else zeile
    text = re.sub(r"^\s*(\d{1,2}\s+)?(\+/-|[+\-=])?\s*", "", text).strip()
    text = re.sub(r"\s{2,}", " ", text)
    return text, werte


def lies_seite(seite: str, vorher: Eintrag | None) -> Eintrag | None:
    """Liest eine Seite; Folgeseiten ohne eigenen Kopf ergänzen den vorherigen Eintrag."""
    stand = _stand(seite)
    zeilen = [z.rstrip() for z in seite.splitlines()]
    pb = pg = produkt = None
    for z in zeilen[:8]:
        s = z.strip()
        pb = pb or KOPF_PB.match(s)
        pg = pg or KOPF_PG.match(s)
        produkt = produkt or KOPF_PRODUKT.match(s)
    if not (stand and pg):
        return None
    erstes_planjahr = int(stand[3:7])
    produkt_nr = produkt.group(1) if produkt else ""
    if vorher and vorher.teilplan_nr == pg.group(1) and vorher.produkt_nr == produkt_nr and not any(
        LABEL.match(z) for z in zeilen
    ):
        eintrag = vorher
    else:
        name = re.sub(r"\s{2,}", " ", pg.group(2)).strip()
        eintrag = Eintrag(stand, pb.group(1) if pb else pg.group(1)[:2], pg.group(1), name, produkt_nr,
                          re.sub(r"\s{2,}", " ", produkt.group(2)).strip() if produkt else "")

    feld: str | None = None
    tabelle: str | None = None
    spalten = None
    offen: list[str] = []  # Bezeichnung einer umbrochenen Kennzahl vor der Wertezeile
    letzte: dict | None = None  # Kennzahl, deren Bezeichnung in der nächsten Zeile weitergehen kann
    for i, z in enumerate(zeilen):
        s = z.strip()
        if not s or KOPF_PB.match(s) or KOPF_PG.match(s) or KOPF_PRODUKT.match(s) or s.startswith("Haushaltsplan 20"):
            continue
        if ENDE.match(s):
            tabelle, feld = None, None
            continue
        neue = _spalten(z, zeilen[i - 1] if i else "", erstes_planjahr)
        if neue:
            spalten, offen, letzte, feld = neue, [], None, None
            kopf = s if not re.match(r"^(Ergebnis\s+)?(Ist|Plan|20\d\d)", s) else " ".join(
                zeilen[j].strip() for j in range(max(0, i - 3), i))
            if KENNZAHL_KOPF.search(kopf) or "Kennzahl" in kopf:
                tabelle = "Kennzahl"
            elif "Ergebnis" in kopf:
                tabelle = "Ergebnis"
            continue
        if tabelle and spalten:
            if ERGEBNIS_KOPF.match(s) or KENNZAHL_KOPF.match(s) or s in {"Ergebnis Plan", "Ergebnis"}:
                continue
            text, werte = _werte(z, spalten)
            if not werte:
                if letzte is not None and not offen:
                    letzte["kennzahl"] += " " + text  # zweite Zeile einer umbrochenen Bezeichnung
                    letzte = None
                else:
                    offen.append(text)
                continue
            if not text and offen:
                text = " ".join(offen)
                warte = True
            else:
                warte = False
            offen = []
            if not text:
                continue
            gruppe = {"kennzahl": text}
            for jahr, wert in werte.items():
                typ = next(t for _, j, t in spalten if j == jahr)
                eintrag.werte.append({"art": tabelle, "kennzahl_ref": gruppe, "jahr": jahr, "typ": typ, "wert": wert})
            letzte = gruppe if warte else None
            continue
        m = LABEL.match(s)
        if m and z.startswith(m.group(1)):
            schluessel = next(v for k, v in TEXTFELDER.items() if m.group(1).startswith(k))
            feld = schluessel
            rest = s[m.end():].strip()
            eintrag.texte[feld] = (eintrag.texte.get(feld, "") + " " + rest).strip()
        elif feld and z.startswith(" "):
            eintrag.texte[feld] = (eintrag.texte.get(feld, "") + " " + s).strip()
    return eintrag


def lies_band(pfad: Path) -> list[Eintrag]:
    eintraege: list[Eintrag] = []
    for seite in pfad.read_text(encoding="utf-8").split("\f"):
        eintrag = lies_seite(seite, eintraege[-1] if eintraege else None)
        if eintrag is not None and (not eintraege or eintrag is not eintraege[-1]):
            eintraege.append(eintrag)
    return eintraege


def normiere(kennzahl: str, produkt: str) -> str:
    """Gleicher Schlüssel für eine Kennzahl über Pläne hinweg (Schreibweisen haben sich geändert)."""
    k = kennzahl
    for alt, neu in (("Schüler/Innen", "Schüler*innen"), ("Schüler/innen", "Schüler*innen"), ("Schüler/-in", "Schüler*in"),
                     ("Schüler/in", "Schüler*in"), ("IT/ pro", "IT pro"), ("Erlöse", "Leistungen")):
        k = k.replace(alt, neu)
    if produkt:
        k = k.replace(f" ({produkt})", "")
    k = re.sub(r"\s+", " ", k).strip()
    return re.sub(r"^Kostendeckungsgrad.*", "Kostendeckungsgrad in %", k)


def _text(t: str) -> str:
    """Textfeld ohne den Kopf der folgenden Tabelle ("Ergebnis      Plan") und ohne Layout-Leerraum."""
    t = re.sub(r"\s+(?:Vorl\.\s*)?(?:Ergebnis|Ist)?(?:\s+Plan)*\s*$", "", t) if re.search(r"(Ergebnis|Plan)\s*$", t) else t
    return re.sub(r"\s{2,}", " ", t).strip()


def tabellen(eintraege: list[Eintrag]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Steckbriefe (ein Text-Datensatz je Produktgruppe/Produkt) und Kennzahlen im Langformat."""
    steck, werte = [], []
    for e in eintraege:
        basis = {"stand": e.stand, "produktbereich_nr": e.produktbereich_nr, "teilplan_nr": e.teilplan_nr,
                 "teilplan": e.teilplan, "produkt_nr": e.produkt_nr, "produkt": e.produkt}
        steck.append({**basis, **{v: _text(e.texte.get(v, "")) for v in TEXTFELDER.values()}})
        for w in e.werte:
            name = w["kennzahl_ref"]["kennzahl"]
            if len(name) > 200:  # Fußnote, keine Kennzahl
                continue
            werte.append({"stand": e.stand, "teilplan_nr": e.teilplan_nr, "produkt_nr": e.produkt_nr, "art": w["art"], "kennzahl": name, "schluessel": normiere(name, e.produkt),
                          "jahr": w["jahr"], "typ": w["typ"], "wert": w["wert"]})
    s = pd.DataFrame(steck)
    s = s.drop(columns=[c for c in ["dezernent"] if c in s]).drop_duplicates(["stand", "teilplan_nr", "produkt_nr"],
                                                                                keep="first")
    k = pd.DataFrame(werte).drop_duplicates(["stand", "teilplan_nr", "produkt_nr", "art", "kennzahl", "jahr"])
    return s, k
