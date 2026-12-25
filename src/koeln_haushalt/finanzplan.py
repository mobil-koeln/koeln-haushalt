"""Liest aus Band 1 die Investitionsmaßnahmen (Teilfinanzplan B) und die Erläuterungen je Produktgruppe.

Investitionen: Jede Maßnahme oberhalb der Wertgrenze hat einen Block mit Ein- und Auszahlungen je Jahr, dem
bereits bereitgestellten Betrag und der Gesamtsumme. Ab 2025/2026 tragen die Zeilen Nummern (1–14), davor nur
Bezeichnungen. Jeder Block wird gegen seine Saldozeile geprüft.

Erläuterungen: Freitext der Stadt zu den Zeilen der Teilergebnis- und Teilfinanzpläne ("Zeile 16 (sonstige
ordentl. Aufwendungen): In dieser Zeile werden schwerpunktmäßig die Mietaufwendungen ...").
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from .pdf import zahl as pdf_zahl

MASSNAHME = re.compile(r"^\s*(\d{4}-\d{4}-\w-\w{4})\s+(.*\S)\s*$")
ZAHL = re.compile(r"(?<![\w.])-?\d{1,3}(?:\.\d{3})*(?![\w.])")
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


def erlaeuterungen(pfad: Path) -> pd.DataFrame:
    """Erläuterungen je Produktgruppe und Zeile; Tabellen bleiben als Zeilen mit ' | ' zwischen den Zellen."""
    abschnitte: list[dict] = []
    aktuell: dict | None = None
    for seite in pfad.read_text(encoding="utf-8").split("\f"):
        zeilen = seite.splitlines()
        if not zeilen or "Erläuterungen" not in " ".join(zeilen[:2]):
            continue
        stand = _stand(seite)
        teilplan = next((m.group(1) for z in zeilen[:10] if (m := GRUPPE.match(z))), None)
        if not teilplan:
            continue
        plan = aktuell["plan"] if aktuell and aktuell["teilplan_nr"] == teilplan else "Teilergebnisplan"
        for z in zeilen[1:]:
            s = z.strip()
            if not s or (re.fullmatch(r"\d{1,4}", s) and not re.fullmatch(r"20\d\d", s)) or GRUPPE.match(z) or s.startswith("Produktbereich"):
                continue
            if s in {"Teilergebnisplan", "Teilfinanzplan", "Teilfinanzplan (A)", "Teilfinanzplan (B)"} or s.startswith(
                    "Teilfinanzplan"):
                plan = "Teilfinanzplan" if s.startswith("Teilfinanzplan") else "Teilergebnisplan"
                aktuell = None
                continue
            m = re.match(r"^Zeilen?\s+(\d{1,2})(?:\s*(?:und|bis|-|–|,)\s*\d{1,2})*\s*\(([^)]*)\)?\s*:?\s*(.*)$", s)
            if m:
                titel = m.group(2).strip()
                if plan == "Teilergebnisplan" and re.search(r"Einzahlung|Auszahlung", titel):
                    plan = "Teilfinanzplan"
                aktuell = {"stand": stand, "teilplan_nr": teilplan, "plan": plan, "zeile_nr": int(m.group(1)),
                           "titel": titel, "zeilen": [m.group(3)] if m.group(3) else [], "roh": []}
                abschnitte.append(aktuell)
                continue
            if aktuell is None or aktuell["teilplan_nr"] != teilplan:
                aktuell = {"stand": stand, "teilplan_nr": teilplan, "plan": plan, "zeile_nr": 0,
                           "titel": "Allgemein", "zeilen": [], "roh": []}
                abschnitte.append(aktuell)
            aktuell["zeilen"].append(re.sub(r"\s{3,}", " | ", s))
            aktuell["roh"].append(z.rstrip())
    df = pd.DataFrame(abschnitte)
    if df.empty:
        return df
    df["text"] = df.pop("zeilen").map("\n".join)
    df["posten"] = [_posten(roh, st) for roh, st in zip(df.pop("roh"), df["stand"], strict=True)]
    return df[df["text"].str.strip() != ""].reset_index(drop=True)


def _ist_text(zeile: str) -> bool:
    return bool(zeile.strip()) and not re.search(r"\d", zeile.strip()[-4:])


def _posten(roh: list[str], stand: str) -> list[dict]:
    """Einzelposten aus den Tabellen einer Erläuterung, z. B. "Gewerbesteuer | 1.816.824.000 | ...".

    Umbrochene Bezeichnungen stehen über und unter der Wertezeile ("Gemeindeanteil an der" / Werte /
    "Einkommensteuer"); sie werden wieder zusammengesetzt.
    """
    from .steckbrief import _spalten, _werte

    erstes_planjahr = int(stand[3:7])
    ergebnis: list[dict] = []
    spalten = None
    verbraucht: set[int] = set()
    for i, z in enumerate(roh):
        # Kopfzeile: ab der ersten Jahresspalte nur Jahre und Spaltentitel, kein Fließtext (der auch Jahre enthält)
        erste = re.search(r"((Vorl\.\s*)?(Ergebnis|Plan|Ist)\s*)?20\d\d", z)
        rest = re.sub(r"Vorl\.|Ergebnis|Plan|Ist|20\d\d|[\s|():]", "", z[erste.start():]) if erste else "x"
        neue = _spalten(z, "", erstes_planjahr, mindestens=2) if not rest else None
        if neue:
            # eine einzelne Jahreszahl in der Zeile darunter gehört zum Kopf ("Ergebnis" / ... / "2025")
            if i + 1 < len(roh) and re.fullmatch(r"\s*20\d\d\s*", roh[i + 1]):
                m = re.search(r"20\d\d", roh[i + 1])
                jahr = int(m.group())
                neue = sorted(neue + [(m.end(), jahr, "Ist" if jahr <= erstes_planjahr - 2 else "Plan")])
                verbraucht.add(i + 1)
            spalten = neue
            continue
        if spalten is None or i in verbraucht:
            continue
        if _ist_text(z) and len(z.strip()) > 90:
            spalten = None  # Fließtext: Tabelle zu Ende
            continue
        text, werte = _werte(z, spalten)
        if not werte:
            continue
        teile = [text] if text else []
        vor = roh[i - 1] if i else ""
        if i - 1 not in verbraucht and _ist_text(vor) and len(vor.strip()) < 70 and not vor.strip().endswith((".", ":")) \
                and not _spalten(vor, "", erstes_planjahr) and "Angaben in" not in vor:
            teile.insert(0, vor.strip())
            verbraucht.add(i - 1)
        bisher = " ".join(teile)
        offen = not text or re.search(r"(/|-|,|\b(und|oder|der|die|das|des|für|von|an|zur|zum|im|in|mit|nach|aus|bei)"
                                      r"|\b[a-zäöüß][\wäöüß.]*)$", bisher)
        if i + 1 < len(roh) and offen:
            nach, danach = roh[i + 1], roh[i + 2] if i + 2 < len(roh) else ""
            folgt_wertezeile = bool(_werte(danach, spalten)[1]) and not _werte(danach, spalten)[0]
            if _ist_text(nach) and len(nach.strip()) < 70 and not nach.strip().endswith(".") and not folgt_wertezeile:
                teile.append(nach.strip())
                verbraucht.add(i + 1)
        name = re.sub(r"\s+", " ", " ".join(teile)).strip(" *|")
        if not name or name.startswith("Angaben"):
            continue
        for jahr, wert in werte.items():
            typ = next(t for _, j, t in spalten if j == jahr)
            ergebnis.append({"posten": name, "jahr": jahr, "typ": typ, "wert": wert})
    return ergebnis
