"""Liest aus Band 1 die Investitionsmaßnahmen (Teilfinanzplan B) und die Erläuterungen je Produktgruppe.

Investitionen: Jede Maßnahme oberhalb der Wertgrenze hat einen Block mit Ein- und Auszahlungen je Jahr, dem
bereits bereitgestellten Betrag und der Gesamtsumme. Ab 2025/2026 tragen die Zeilen Nummern (1–14), davor nur
Bezeichnungen. Jeder Block wird gegen seine Saldozeile geprüft.

Erläuterungen: Freitext der Stadt zu den Zeilen der Teilergebnis- und Teilfinanzpläne ("Zeile 16 (sonstige
ordentl. Aufwendungen): In dieser Zeile werden schwerpunktmäßig die Mietaufwendungen ...").
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

import pandas as pd

from . import tabellen
from .pdf import zahl as pdf_zahl

MASSNAHME = re.compile(r"^\s*(\d{4}-\d{4}-\w-\w{4})\s+(.*\S)\s*$")
ZAHL = re.compile(r"(?<![\w.])-?\d{1,3}(?:\.\d{3})*(?![\w.])")
WERT = re.compile(r"-?\s?\d{1,3}(?:\.\d{3})*(?:,\d+)?(?![\d.])")
EINHEIT = re.compile(r"\bin\s+(Mio|T€|T EUR|TEUR|Tausend|Tsd|€|Euro|EUR)")
GRUPPE = re.compile(r"^\s*Produktgruppe:?\s+(\d{4})\b")
STAND = re.compile(r"Haushaltsplan\s+(20\d\d(?:/20\d\d)?)")

# Zeilennummern des Teilfinanzplans (neues Layout) -> Code, Bezeichnung, Richtung
NUMMERN = {
    1: (1, "Einzahlungen aus Zuwendungen für Investitionsmaßnahmen", "Einzahlung"),
    2: (2, "Einzahlungen aus der Veräußerung von Sachanlagen", "Einzahlung"),
    3: (6, "Einzahlungen aus der Veräußerung von Finanzanlagen", "Einzahlung"),
    4: (7, "Einzahlungen aus Beiträgen und ähnlichen Entgelten", "Einzahlung"),
    5: (8, "Sonstige Investitionseinzahlungen", "Einzahlung"),
    7: (3, "Auszahlungen für den Erwerb von Grundstücken und Gebäuden", "Auszahlung"),
    8: (4, "Auszahlungen für Baumaßnahmen", "Auszahlung"),
    9: (5, "Auszahlungen für den Erwerb von beweglichem Anlagevermögen", "Auszahlung"),
    10: (9, "Auszahlungen für den Erwerb von Finanzanlagen", "Auszahlung"),
    11: (10, "Auszahlungen von aktivierbaren Zuwendungen", "Auszahlung"),
    12: (11, "Sonstige Investitionsauszahlungen", "Auszahlung"),
}
# Bezeichnungen im alten Layout -> Zeilennummer des neuen Layouts
STICHWORTE = [
    ("investitionszuwendungen", 1), ("zuwendungen für investition", 1), ("veräußerung von sachanlagen", 2),
    ("veräußerung von finanzanlagen", 3), ("beiträgen", 4), ("sonstige investitionseinzahlungen", 5),
    ("grundstücken", 7), ("baumaßnahme", 8), ("bewegl", 9), ("erwerb von finanzanlagen", 10),
    ("aktivierbare", 11), ("sonstige investitionsauszahlungen", 12),
]


def _stand(text: str) -> str:
    m = STAND.search(text[:400])
    return f"HH {m.group(1)}" if m else ""


def _spalten_neu(kopf: list[str]) -> list[tuple[str, int | None, str]] | None:
    """Neues Layout: eine Zeile mit allen Jahren, Verpflichtungsermächtigungen wiederholen Jahre."""
    for z in kopf:
        jahre = [int(j) for j in re.findall(r"\b(20\d\d)\b", z)]
        if len(jahre) >= 7 and not re.search(r"[A-Za-z]", z):
            spalten, hoechstes = [], 0
            for i, j in enumerate(jahre):
                if i == 0:
                    spalten.append(("Ansatz", j, "Ist"))
                elif j <= hoechstes:
                    spalten.append(("Verpflichtungsermächtigung", j, "Plan"))
                else:
                    spalten.append(("Ansatz", j, "Plan"))
                hoechstes = max(hoechstes, j)
            return spalten + [("bisher", None, ""), ("summe", None, "")]
    return None


def _spalten_alt(kopf: list[str], erstes_planjahr: int) -> list[tuple[str, int | None, str]] | None:
    """Altes Layout: 'Ergebnis 2018  Plan 2019 ... Verpflichtungs- ... bisher  Summe' über zwei Zeilen."""
    marken = []
    for z in kopf:
        for m in re.finditer(r"(Vorl\.\s*)?Ergebnis(?:\s+20\d\d)?|Plan\s+(20\d\d)|Verpflichtungs|bisher|Summe", z):
            marken.append((m.start(), m.group(0), m.group(2)))
    if not any("Plan" in g for _, g, _ in marken):
        return None
    marken.sort()
    spalten = []
    for _, g, j in marken:
        if "Ergebnis" in g:
            inline = re.search(r"20\d\d", g)
            jahr = int(inline.group()) if inline else erstes_planjahr - 2
            spalten.append(("Ansatz", jahr, "Ist (vorläufig)" if "Vorl" in g else "Ist"))
        elif j:  # HH 2019 druckt rechts eine Spalte "Plan 2014", die nicht zum Plan gehört
            spalten.append(("Ansatz", int(j) if int(j) >= erstes_planjahr - 1 else None, "Plan"))
        elif g.startswith("Verpflichtungs"):
            spalten.append(("Verpflichtungsermächtigung", erstes_planjahr, "Plan"))
        elif g == "bisher":
            spalten.append(("bisher", None, ""))
        elif g == "Summe":
            spalten.append(("summe", None, ""))
    return spalten


def investitionen(pfad: Path) -> tuple[pd.DataFrame, list[str]]:
    """Alle Maßnahmen eines Bandes im Format von data/investitionen.csv, dazu Prüfhinweise."""
    zeilen_out: list[dict] = []
    hinweise: list[str] = []
    for nr_seite, seite in enumerate(pfad.read_text(encoding="utf-8").split("\f"), start=1):
        if "Investitionen oberhalb der Wertgrenze" not in seite[:600]:
            continue
        stand = _stand(seite)
        if not stand:
            continue
        zeilen = seite.splitlines()
        teilplan = next((m.group(1) for z in zeilen[:10] if (m := GRUPPE.match(z))), "")
        erste = next((i for i, z in enumerate(zeilen) if MASSNAHME.match(z)), None)
        if erste is None:
            continue
        kopf = zeilen[:erste]
        spalten = _spalten_neu(kopf) or _spalten_alt(kopf, int(stand[3:7]))
        if not spalten:
            raise ValueError(f"{pfad.name} S. {nr_seite}: Spaltenkopf nicht erkannt")
        neu = _spalten_neu(kopf) is not None
        massnahme = None
        text: list[str] = []
        bloecke: dict[str, dict] = {}
        for z in zeilen[erste:]:
            m = MASSNAHME.match(z)
            if m:
                massnahme = (m.group(1), re.sub(r"\s{2,}", " ", m.group(2)))
                bloecke.setdefault(massnahme[0], {"name": massnahme[1], "zeilen": {}, "saldo": None})
                text = []
                continue
            if massnahme is None or "verteilen sich" in z or z.strip().startswith("Verpflichtungsermächtigungen"):
                continue
            zahlen = list(ZAHL.finditer(z))
            werte = [pdf_zahl(x.group()) for x in zahlen]
            if len(werte) < len(spalten):
                if z.strip():
                    text.append(z.strip())
                continue
            werte = werte[-len(spalten):]
            vorne = z[: zahlen[-len(spalten)].start()].strip()
            if neu:
                k = re.match(r"^(\d{1,2})\b", vorne)
                nummer = int(k.group(1)) if k else None
            else:
                bezeichnung = (" ".join(text) + " " + vorne).lower()
                nummer = 14 if bezeichnung.strip().startswith("saldo") or "saldo" in vorne.lower() else next(
                    (n for s, n in STICHWORTE if s in bezeichnung), None)
            text = []
            block = bloecke[massnahme[0]]
            if nummer == 14:
                block["saldo"] = werte
            elif nummer in NUMMERN:
                block["zeilen"][nummer] = werte
            elif nummer is not None or any(werte):
                hinweise.append(f"{stand} {massnahme[0]} (S. {nr_seite}): Zeile nicht erkannt: {vorne or text}")
        for nr, block in bloecke.items():
            if block["saldo"] is not None and block["zeilen"]:
                summe = [sum((1 if NUMMERN[n][2] == "Einzahlung" else -1) * w[i] for n, w in block["zeilen"].items())
                         for i in range(len(spalten))]
                if any(abs(a - b) > 2 for a, b in zip(summe, block["saldo"], strict=True)):
                    hinweise.append(f"{stand} {nr} (S. {nr_seite}): Saldo stimmt nicht mit den Einzelzeilen überein")
            for n, w in block["zeilen"].items():
                code, name, richtung = NUMMERN[n]
                bisher = next((w[i] for i, s in enumerate(spalten) if s[0] == "bisher"), 0.0)
                for i, (art, jahr, typ) in enumerate(spalten):
                    if jahr is None or not w[i]:
                        continue
                    zeilen_out.append({
                        "stand": stand, "massnahme_nr": nr, "massnahme": block["name"],
                        "teilplan_nr": teilplan or nr[5:9], "amt_nr": "", "amt": "", "dezernat": "",
                        "zeile_nr": code, "zeile": name, "richtung": richtung, "art": art, "jahr": jahr, "typ": typ,
                        "betrag_eur": w[i], "bisher_bereitgestellt_eur": bisher,
                    })
    df = pd.DataFrame(zeilen_out)
    if not df.empty:  # eine Maßnahme kann auf zwei Seiten stehen (Seitenumbruch): doppelte Zeilen entfernen
        df = df.drop_duplicates(["stand", "massnahme_nr", "zeile_nr", "art", "jahr"])
    return df, hinweise


def _seiteninhalt(pfad: Path, pdf: Path) -> Iterator[tuple[str, list[str | list[str]]]]:
    """Erläuterungsseiten als (Seitentext, Zeilen). Tabellen kommen zellgenau aus dem PDF."""
    seiten = pfad.read_text(encoding="utf-8").split("\f")
    nummern = [i for i, s in enumerate(seiten) if "Erläuterungen" in " ".join(s.splitlines()[:2])]
    aus_pdf = dict(tabellen.seiten(pdf, nummern))
    for i in nummern:
        text = [re.sub(r"\s{2,}", " ", z.strip()) for z in seiten[i].splitlines()]
        # Fließtext in der Fassung von pdftotext: Die Reihenfolge von Satzzeichen stimmt dort
        lesbar = {"".join(sorted(z.replace(" ", ""))): z for z in text}
        yield seiten[i], [z if isinstance(z, list) else lesbar.get("".join(sorted(z.replace(" ", ""))), z) for z in aus_pdf[i]]


def erlaeuterungen(pfad: Path, pdf: Path) -> pd.DataFrame:
    """Erläuterungen je Produktgruppe und Zeile; Tabellenzeilen stehen als Zellen mit ' | ' dazwischen."""
    abschnitte: list[dict] = []
    aktuell: dict | None = None
    for seite, zeilen in _seiteninhalt(pfad, pdf):
        stand = _stand(seite)
        teilplan = next((m.group(1) for z in seite.splitlines()[:10] if (m := GRUPPE.match(z))), None)
        if not teilplan:
            continue
        plan = aktuell["plan"] if aktuell and aktuell["teilplan_nr"] == teilplan else "Teilergebnisplan"
        for z in zeilen[1:]:
            if isinstance(z, str):
                s = z.strip()
                if not s or (re.fullmatch(r"\d{1,4}", s) and not re.fullmatch(r"20\d\d", s)) or GRUPPE.match(z) or s.startswith(
                        ("Produktbereich", "Verantwortliche/r Dezernent")):
                    continue
                if s.startswith("Teilfinanzplan") and len(s) < 22 or s == "Teilergebnisplan":
                    plan = "Teilfinanzplan" if s.startswith("Teilfinanzplan") else "Teilergebnisplan"
                    aktuell = None
                    continue
                m = re.match(r"^Zeilen?\s*(\d{1,2})(?:\s*(?:und|bis|-|–|,)\s*\d{1,2})*\s*\(([^)]*)\)?\s*:?\s*(.*)$", s)
                if m:
                    titel = m.group(2).strip()
                    if plan == "Teilergebnisplan" and re.search(r"Einzahlung|Auszahlung", titel):
                        plan = "Teilfinanzplan"
                    aktuell = {"stand": stand, "teilplan_nr": teilplan, "plan": plan, "zeile_nr": int(m.group(1)),
                               "titel": titel, "zeilen": [m.group(3)] if m.group(3) else []}
                    abschnitte.append(aktuell)
                    continue
            if aktuell is None or aktuell["teilplan_nr"] != teilplan:
                aktuell = {"stand": stand, "teilplan_nr": teilplan, "plan": plan, "zeile_nr": 0,
                           "titel": "Allgemein", "zeilen": []}
                abschnitte.append(aktuell)
            aktuell["zeilen"].append(z)
    df = pd.DataFrame(abschnitte)
    if df.empty:
        return df
    inhalt = df.pop("zeilen")
    df["text"] = ["\n".join(z if isinstance(z, str) else tabellen.ZELLE.join(c.replace("|", "/") for c in z) for z in zeilen)
                  for zeilen in inhalt]
    df["posten"] = [_posten(zeilen, st) for zeilen, st in zip(inhalt, df["stand"], strict=True)]
    return df[df["text"].str.strip() != ""].reset_index(drop=True)


def _jahresspalten(kopf: list[str], erstes_planjahr: int) -> dict[int, tuple[int, str]]:
    """Spaltennummer -> (Jahr, Typ) aus einer Kopfzeile wie ["", "Ergebnis 2025", "Plan 2026"]."""
    spalten = {}
    for i, zelle in enumerate(kopf):
        jahre = set(re.findall(r"\b20\d\d\b", zelle))
        rest = re.sub(r"Vorl\.?|Vorläufiges|Ergebnis|Rechnungs|Planwert|Plan|Ansatz|Ist|HPL|Hpl\.?|20\d\d|EUR|Euro|[\s():€.\-*]", "", zelle, flags=re.IGNORECASE)
        if len(jahre) != 1 or rest:
            continue
        jahr = int(jahre.pop())
        if re.search(r"Vorl", zelle, re.IGNORECASE):
            typ = "Ist (vorläufig)"
        elif re.search(r"Ergebnis|Ist", zelle):
            typ = "Ist"
        elif re.search(r"Plan|Ansatz", zelle):
            typ = "Plan"
        else:
            typ = "Ist" if jahr <= erstes_planjahr - 2 else "Plan"
        spalten[i] = (jahr, typ)
    jahre = [j for j, _ in spalten.values()]
    return spalten if len(jahre) >= 2 and len(set(jahre)) == len(jahre) else {}


def _posten(zeilen: list[str | list[str]], stand: str) -> list[dict]:
    """Einzelposten aus den Tabellen einer Erläuterung, z. B. ["Gewerbesteuer", "1.816.824.000", …].

    Der Kopf gilt auch nach einem Seitenumbruch weiter, solange die Spaltenzahl gleich bleibt.
    """
    ergebnis: list[dict] = []
    spalten: dict[int, tuple[int, str]] = {}
    breite, faktor = 0, 1.0
    for z in zeilen:
        if m := EINHEIT.search(z if isinstance(z, str) else " ".join(z)):
            faktor = {"M": 1e6, "T": 1e3}.get(m.group(1)[0], 1.0)
        if isinstance(z, str):
            if len(z) > 90:
                spalten = {}  # Fließtext: Tabelle zu Ende
            continue
        if tabellen.ist_kopf(z):
            spalten, breite = _jahresspalten(z, int(stand[3:7])), len(z)
            continue
        if not spalten:
            continue
        if len(z) != breite:
            # Mit oder ohne eigene Spalte für die Nummer: die Jahresspalten stehen rechts und müssen Beträge enthalten
            versatz = len(z) - breite
            if abs(versatz) != 1 or min(spalten) + versatz < 1 or max(spalten) != breite - 1 or not all(
                    tabellen.ist_betrag(c) or not c for c in z[min(spalten) + versatz:]):
                continue
            erste = min(spalten)
            z = [" ".join(c for c in z[: erste + versatz] if c), *[""] * (erste - 1), *z[erste + versatz:]]
        name = re.sub(r"(\s*\*+,?)+$", "", " ".join(c for c in z[: min(spalten)] if c)).strip(" *")
        if not name or name.startswith("Angaben"):
            continue
        for i, (jahr, typ) in spalten.items():
            if m := WERT.match(z[i]):
                wert = float(m.group().replace(" ", "").replace(".", "").replace(",", ".")) * faktor
                ergebnis.append({"posten": name, "jahr": jahr, "typ": typ, "wert": round(wert, 2)})
    return ergebnis
