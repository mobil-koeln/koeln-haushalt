"""Liest Tabellen aus den Erläuterungsseiten zellgenau über die Linien im PDF.

`pdftotext -layout` verliert die Zellgrenzen: umbrochene Bezeichnungen und Zahlen landen in getrennten Zeilen, und
nach einem Seitenumbruch passen die Spaltenlagen nicht mehr zu den Jahren im Kopf. Die Tabellen sind im PDF aber mit
Linien gezeichnet. pdfplumber liefert die Zellen; hier werden sie zu Zeilen mit fester Spaltenzahl zusammengesetzt.
"""

from __future__ import annotations

import re
import statistics
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

ZELLE = " | "
BETRAG = re.compile(r"(?<![\w.,/])-?\d{1,3}(?:\.\d{3})+(?:,\d+)?(?![\w.,]\d)|^-?\d{1,3}(?:,\d+)?(?=$|\s|%)")
JAHR = re.compile(r"\b(20\d\d)\b")
KOPFZELLE = re.compile(r"(?:Vorl\.?\s*)?(?:Ergebnis|Plan|Planwert|Ansatz|Ist)\b(?:\s*20\d\d)?", re.IGNORECASE)


@dataclass
class Zelle:
    x0: float
    top: float
    x1: float
    bottom: float
    text: str

    @property
    def breite(self) -> float:
        return self.x1 - self.x0


def ist_betrag(text: str) -> bool:
    return bool(BETRAG.search(text)) and not JAHR.fullmatch(text.strip())


def verbinde(zeilen: list[str]) -> str:
    """Verbindet umbrochene Zeilen und löst Silbentrennung auf ("Zuwendun-" + "gen", aber "Hoch-" + "und")."""
    text = ""
    for z in (z.strip() for z in zeilen):
        if not z:
            continue
        if re.search(r",\d$", text) and re.fullmatch(r"\d", z):  # umbrochene Nachkommastelle
            text += z
            continue
        if re.search(r"[a-zäöüß]-$", text) and re.match(r"(?!(?:und|oder|bzw|sowie|u\.)\b)[a-zäöüß]", z):
            text = text[:-1] + z
        elif re.search(r"\w[-/]$", text) and re.match(r"[A-ZÄÖÜ]", z):
            text += z
        else:
            text += (" " if text else "") + z
    return text


def _zeilen(woerter: list[dict]) -> list[tuple[float, str, list[dict]]]:
    """Wörter zu Textzeilen (Mitte, Text, Wörter)."""
    zeilen: list[list[dict]] = []
    for w in sorted(woerter, key=lambda w: (w["top"] + w["bottom"]) / 2):
        mitte = (w["top"] + w["bottom"]) / 2
        if zeilen and abs(mitte - (zeilen[-1][0]["top"] + zeilen[-1][0]["bottom"]) / 2) < 4:
            zeilen[-1].append(w)
        else:
            zeilen.append([w])
    return [((z[0]["top"] + z[0]["bottom"]) / 2, " ".join(w["text"] for w in sorted(z, key=lambda w: w["x0"])), z) for z in zeilen]


def _baender(zellen: list[Zelle]) -> list[list[Zelle]]:
    """Fasst Zellen zu Tabellenzeilen zusammen: verbundene (höhere) Zellen halten ihre Teilzeilen zusammen."""
    baender: list[list[Zelle]] = []
    unten = 0.0
    for z in sorted(zellen, key=lambda z: (z.top, z.x0)):
        if baender and z.top < unten - 2:
            baender[-1].append(z)
            unten = max(unten, z.bottom)
        else:
            baender.append([z])
            unten = z.bottom
    ergebnis = []
    for band in baender:
        # Eine Zelle über mehrere Datenzeilen (Gruppenname links) darf diese nicht zu einer Zeile verschmelzen
        betraege = [z for z in band if ist_betrag(z.text) and not re.fullmatch(r"[1-9]", z.text)]
        oben = sorted({round(z.top) for z in betraege if any(
            abs(z.x0 - a.x0) < 15 and a is not z and abs(z.top - a.top) > 4 for a in betraege)})
        starts = [t for i, t in enumerate(oben) if i == 0 or t - oben[i - 1] > 4]
        if len(starts) < 2:
            ergebnis.append(band)
            continue
        teile: list[list[Zelle]] = [[] for _ in starts]
        for z in band:
            teile[max((i for i, t in enumerate(starts) if t <= z.top + 4), default=0)].append(z)
        ergebnis += teile
    return ergebnis


def _spalten(baender: list[list[Zelle]]) -> list[tuple[float, float]]:
    """Spaltenlagen (x0, x1) aus den Datenzeilen mit der häufigsten Zellenzahl."""
    daten = []
    for band in baender:
        if sum(ist_betrag(z.text) for z in band) < 2:
            continue
        zeile: list[tuple[float, float]] = []
        for z in sorted(band, key=lambda z: z.x0):
            if zeile and z.x0 < zeile[-1][1] - 2:  # gestapelte Teilzellen derselben Spalte
                zeile[-1] = (zeile[-1][0], max(zeile[-1][1], z.x1))
            else:
                zeile.append((z.x0, z.x1))
        daten.append(zeile)
    if not daten:
        return []
    anzahl = max(Counter(len(z) for z in daten).items(), key=lambda kv: (kv[1], kv[0]))[0]
    passend = [z for z in daten if len(z) == anzahl]
    return [(statistics.median(z[i][0] for z in passend), statistics.median(z[i][1] for z in passend)) for i in range(anzahl)]


def _zeile(band: list[Zelle], spalten: list[tuple[float, float]], kopf: bool) -> list[str]:
    zellen: list[list[Zelle]] = [[] for _ in spalten]
    for z in sorted(band, key=lambda z: (z.top, z.x0)):
        deckung = [max(0.0, min(z.x1, b) - max(z.x0, a)) / (b - a) for a, b in spalten]
        if kopf and (ueber := [i for i, d in enumerate(deckung) if d > 0.6]) and len(ueber) > 1:
            for i in ueber:  # Überschrift über mehrere Spalten ("Plan" über 2027 und 2028)
                zellen[i].append(z)
        elif max(deckung) > 0:
            zellen[deckung.index(max(deckung))].append(z)
    zeile = [verbinde([z.text for z in c]) for c in zellen]
    for i in range(1, len(zeile) - 1):  # fehlende Trennlinie: zwei Beträge in einer Zelle, die nächste ist leer
        if not zeile[i + 1] and (m := re.fullmatch(r"(-?\d[\d.]*) (-?\d[\d.]*)", zeile[i])):
            zeile[i], zeile[i + 1] = m.groups()
    return zeile


def _abschnitte(baender: list[list[Zelle]]) -> list[list[list[Zelle]]]:
    """Trennt aneinandergrenzende Tabellen: Nach Fließtext über die ganze Breite können die Spalten anders liegen."""
    links = min(z.x0 for b in baender for z in b)
    rechts = max(z.x1 for b in baender for z in b)
    teile: list[list[list[Zelle]]] = [[]]
    for band in baender:
        fliesstext = len(band) == 1 and band[0].breite > 0.85 * (rechts - links)
        if fliesstext != (bool(teile[-1]) and len(teile[-1][-1]) == 1 and teile[-1][-1][0].breite > 0.85 * (rechts - links)):
            teile.append([])
        teile[-1].append(band)
    return [t for t in teile if t]


def _tabelle(zellen: list[Zelle]) -> tuple[list[tuple[float, str | list[str]]], list[tuple[float, float, list[tuple[float, float]]]]]:
    """Zeilen einer gezeichneten Tabelle (Datenzeilen als Zellenliste, zellenlose als Text) und die Spaltenlagen
    je Abschnitt als (oben, unten, Spalten)."""
    aus: list[tuple[float, str | list[str]]] = []
    lagen = []
    for baender in _abschnitte(_baender(zellen)):
        spalten = _spalten(baender)
        if len(spalten) < 2:
            aus += [(min(z.top for z in b), " ".join(z.text for z in sorted(b, key=lambda z: z.x0))) for b in baender]
            continue
        lagen.append((min(z.top for b in baender for z in b), max(z.bottom for b in baender for z in b), spalten))
        for band in baender:
            oben = min(z.top for z in band)
            if len(band) == 1 and band[0].breite > 0.6 * (spalten[-1][1] - spalten[0][0]):
                aus.append((oben, band[0].text))
                continue
            kopf = not any(ist_betrag(z.text) for z in band) and any(
                JAHR.search(z.text) or re.search("Ergebnis|Plan|Ansatz", z.text) for z in band)
            zeile = _zeile(band, spalten, kopf)
            if any(zeile):
                aus.append((oben, zeile))
    return aus, lagen


def _lose_zeile(woerter: list[dict], spalten: list[tuple[float, float]]) -> list[str] | None:
    """Tabellenzeile ohne Rahmen (nach einem Seitenumbruch fehlt die obere oder untere Linie): Werte je Spaltenlage."""
    zellen: list[list[str]] = [[] for _ in spalten]
    for w in sorted(woerter, key=lambda w: w["x0"]):
        mitte = (w["x0"] + w["x1"]) / 2
        i = next((i for i, (a, b) in enumerate(spalten) if a <= mitte <= b), None)
        if i is None:
            return None
        zellen[i].append(w["text"])
    zeile = [" ".join(z) for z in zellen]
    werte = [re.sub(r"\s*€$", "", z) for z in zeile[1:]]
    passt = all(BETRAG.fullmatch(z) for z in werte) or all(KOPFZELLE.fullmatch(z) for z in werte)
    return zeile if len(zeile) > 2 and passt else None


def kopf_aus_text(text: str) -> list[str] | None:
    """Kopfzeile ohne Linien, etwa allein am Seitenende: "Ergebnis 2025 Plan 2026 Plan 2027"."""
    einzeln = r"(?:Vorl\.?\s*)?(?:Ergebnis|Planwert|Plan|Ansatz|Ist)\s*20\d\d"
    if not re.fullmatch(rf"{einzeln}(?:\s+{einzeln})+", text, re.IGNORECASE):
        return None
    return ["", *re.findall(einzeln, text, re.IGNORECASE)]


def _zusammenfuehren(inhalt: list[str | list[str]]) -> list[str | list[str]]:
    """Kopfzeilen, die über mehrere Tabellenzeilen gehen, und getrennte Bezeichnung/Werte zu einer Zeile verbinden."""
    aus: list[str | list[str]] = []
    for z in inhalt:
        vor = aus[-1] if aus else None
        if isinstance(z, list) and isinstance(vor, list) and len(z) == len(vor):
            nur_name = bool(vor[0]) and not any(vor[1:])
            if nur_name and not z[0] and all(ist_betrag(c) for c in z[1:]):
                aus[-1] = [vor[0], *z[1:]]
                continue
            if ist_kopf(vor) and (ist_kopf(z) or (not vor[0] and z[0] and not any(z[1:]))) and len(z[0]) < 60:
                aus[-1] = [verbinde([a, b]) if a != b else a for a, b in zip(vor, z, strict=True)]
                continue
        aus.append(z)
    return aus


def ist_kopf(zeile: list[str]) -> bool:
    """Kopfzeile: rechts der ersten Spalte nur Jahre und Spaltentitel, keine Beträge."""
    rechts = [z for z in zeile[1:] if z]
    return bool(rechts) and not any(ist_betrag(z) for z in rechts) and any(
        JAHR.search(z) or KOPFZELLE.match(z) for z in rechts)


def lies_seite(seite) -> list[str | list[str]]:
    """Eine PDF-Seite von oben nach unten: Textzeilen als str, Tabellenzeilen als Liste von Zellen."""
    woerter = seite.extract_words(x_tolerance=1.5, y_tolerance=2)
    inhalt: list[tuple[float, str | list[str]]] = []
    frei = list(woerter)
    lagen: list[tuple[float, float, list[tuple[float, float]]]] = []
    for t in seite.find_tables():
        drin = [(w, (w["x0"] + w["x1"]) / 2, (w["top"] + w["bottom"]) / 2) for w in frei]
        kaesten = sorted(set(t.cells), key=lambda c: (c[2] - c[0]) * (c[3] - c[1]))
        je_zelle: dict[tuple, list[dict]] = {}
        for w, x, y in drin:
            kasten = next((c for c in kaesten if c[0] <= x <= c[2] and c[1] <= y <= c[3]), None)
            if kasten:
                je_zelle.setdefault(kasten, []).append(w)
        zellen = []
        for (x0, top, x1, bottom), ws in je_zelle.items():
            zeilen = [(y, z) for y, z, _ in _zeilen(ws)]
            if len(zeilen) > 1 and len(je_zelle) > 1 and x1 - x0 > 0.6 * (t.bbox[2] - t.bbox[0]):
                zellen += [Zelle(x0, y - 4, x1, y + 4, z) for y, z in zeilen]  # Fließtext im Tabellenrahmen
            else:
                zellen.append(Zelle(x0, top, x1, bottom, verbinde([z for _, z in zeilen])))
        benutzt = {id(w) for ws in je_zelle.values() for w in ws}
        # Letzte Spalte ohne Rahmen: Jahre und Beträge rechts neben der Tabelle gehören dazu
        rand = [w for w in frei if w["x0"] > t.bbox[2] - 2 and t.bbox[1] < (w["top"] + w["bottom"]) / 2 < t.bbox[3]]
        for y, text, ws in _zeilen(rand):
            if KOPFZELLE.fullmatch(text) or BETRAG.fullmatch(text):
                zellen.append(Zelle(t.bbox[2] + 1, y - 5, max(w["x1"] for w in rand) + 5, y + 5, text))
                benutzt |= {id(w) for w in ws}
        if not zellen or sum(ist_betrag(z.text) for z in zellen) < 2:
            continue  # Rahmen um Fließtext: unten als Text lesen
        frei = [w for w in frei if id(w) not in benutzt]
        zeilen, neue_lagen = _tabelle(zellen)
        inhalt += zeilen
        lagen += neue_lagen
    for y, text, ws in _zeilen(frei):
        zeile: str | list[str] = text
        for oben, unten, spalten in lagen:
            if oben < y < unten and len(text) < 60 and all(w["x1"] <= spalten[0][1] for w in ws):
                zeile = [text] + [""] * (len(spalten) - 1)  # Bezeichnung in einer Zelle ohne eigene Linien
            elif oben - 60 < y < unten + 60:
                zeile = _lose_zeile(ws, spalten) or zeile
        inhalt.append((y, zeile))
    zeilen = [z for _, z in sorted(inhalt, key=lambda e: e[0])]
    return _zusammenfuehren([(kopf_aus_text(z) or z) if isinstance(z, str) else z for z in zeilen])


def seiten(pdf: Path, nummern: list[int]) -> Iterator[tuple[int, list[str | list[str]]]]:
    """Liest die angegebenen Seiten (ab 0) eines PDFs."""
    import pdfplumber

    with pdfplumber.open(pdf) as dokument:
        for n in nummern:
            seite = dokument.pages[n]
            yield n, lies_seite(seite)
            seite.close()
