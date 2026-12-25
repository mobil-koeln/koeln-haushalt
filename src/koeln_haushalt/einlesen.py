"""Liest die Haushalts-CSVs der Stadt und bringt sie in ein langes, einheitliches Format.

Die Dateien haben je Fassung andere Jahresspalten (IST_2014, Plan_2015 … bzw. IST_2016, Plan_2017 …),
unterschiedliche Zeichensätze (UTF-8 oder Windows-1252) und deutsche Dezimalkommas.
"""

from __future__ import annotations

import io
import re
from pathlib import Path

import pandas as pd

from .config import AUFWAND_ZEILEN, ERTRAG_ZEILEN, INTERN_ZEILEN, INVEST_ART, INVEST_ZEILEN

JAHR_SPALTE = re.compile(r"^(IST|PLAN)_(\d{4})$", re.IGNORECASE)


def lies_csv(pfad: Path) -> pd.DataFrame:
    roh = pfad.read_bytes()
    try:
        text = roh.decode("utf-8")
    except UnicodeDecodeError:
        text = roh.decode("cp1252")
    text = text.lstrip("\ufeff")
    return pd.read_csv(io.StringIO(text), sep=";", dtype=str, keep_default_na=False)


def zahl(wert: str) -> float:
    """'1.234,56' oder '-39406,75' → float; leere Zellen zählen als 0."""
    wert = wert.strip()
    if not wert:
        return 0.0
    return float(wert.replace(".", "").replace(",", "."))


def teile(text: str) -> tuple[str, str]:
    """'01 - Innere Verwaltung' → ('01', 'Innere Verwaltung')."""
    nummer, _, name = text.partition(" - ")
    return nummer.strip(), name.strip()


def art_der_zeile(nummer: int) -> str:
    if nummer in ERTRAG_ZEILEN:
        return "Ertrag"
    if nummer in AUFWAND_ZEILEN:
        return "Aufwand"
    if nummer in INTERN_ZEILEN:
        return "Intern"
    raise ValueError(f"Unbekannte Zeile im Teilergebnisplan: {nummer}")


def _jahre_lang(df: pd.DataFrame, id_spalten: list[str]) -> pd.DataFrame:
    jahr_spalten = [s for s in df.columns if JAHR_SPALTE.match(s)]
    if not jahr_spalten:
        raise ValueError(f"Keine Jahresspalten gefunden: {list(df.columns)}")
    lang = df.melt(id_vars=id_spalten, value_vars=jahr_spalten, var_name="spalte", value_name="roh")
    teile_ = lang["spalte"].str.extract(JAHR_SPALTE)
    lang["typ"] = teile_[0].str.capitalize()
    lang["jahr"] = teile_[1].astype(int)
    lang["wert"] = lang["roh"].map(zahl)
    return lang.drop(columns=["spalte", "roh"])


def ergebnisplan(pfad: Path, stand: str, gliederung: str) -> pd.DataFrame:
    """Teilergebnisplan je Produktbereich/Teilplan (gliederung='produkt') oder Dezernat/Amt ('amt').

    betrag_eur ist für Erträge und Aufwendungen positiv; interne Leistungen behalten das Vorzeichen der Stadt
    (Aufwand positiv, Ertrag negativ) und heben sich über die ganze Stadt auf.
    """
    df = lies_csv(pfad)
    if gliederung == "produkt":
        ebene1, ebene2 = "Produktbereich", "Teilplan"
        namen = ("produktbereich_nr", "produktbereich", "teilplan_nr", "teilplan")
    elif gliederung == "amt":
        ebene1, ebene2 = "Dezernat", "Amt"
        namen = ("dezernat", None, "amt_nr", "amt")
    else:
        raise ValueError(gliederung)

    lang = _jahre_lang(df, [ebene1, ebene2, "Teilplanzeile"])
    aus = pd.DataFrame(index=lang.index)
    aus["stand"] = stand
    if namen[1]:
        aus[namen[0]], aus[namen[1]] = zip(*lang[ebene1].map(teile))
    else:
        aus[namen[0]] = lang[ebene1].str.replace("DEZ-", "", regex=False).replace("DEZ", "Dezernate")
    aus[namen[2]], aus[namen[3]] = zip(*lang[ebene2].map(teile))
    zeilen = lang["Teilplanzeile"].map(teile)
    aus["zeile_nr"] = [int(n) for n, _ in zeilen]
    aus["zeile"] = [name for _, name in zeilen]
    aus["art"] = aus["zeile_nr"].map(art_der_zeile)
    aus["jahr"] = lang["jahr"]
    aus["typ"] = lang["typ"]
    aus["betrag_eur"] = lang["wert"].where(aus["art"] != "Ertrag", -lang["wert"]).round(2)
    return aus


def investitionen(pfad: Path, stand: str) -> pd.DataFrame:
    """Investitionsmaßnahmen über der Wertgrenze, eine Zeile je Maßnahme, Finanzplanzeile, Art und Jahr."""
    df = lies_csv(pfad)
    df = df[df["FISTL"].str.strip() != ""]
    kennung = df["FISTL"].str.extract(r"^(\d{4}-(\d{4})-\w-\w{4})-(.*)$")
    if kennung.isna().any().any():
        raise ValueError(f"Unbekanntes Format der Finanzstelle: {df.loc[kennung[0].isna(), 'FISTL'].tolist()[:3]}")
    df = df.assign(massnahme_nr=kennung[0], teilplan_nr=kennung[1], massnahme=kennung[2].str.strip())
    lang = _jahre_lang(
        df,
        ["massnahme_nr", "teilplan_nr", "massnahme", "ZEILE_INV", "ART", "BISHER_BEREITGESTELLT", "AMT", "AMT_BEZ", "DEZ_BEZ"],
    )
    zeile = lang["ZEILE_INV"].astype(int)
    unbekannt = set(zeile) - set(INVEST_ZEILEN)
    if unbekannt:
        raise ValueError(f"Unbekannte Investitionszeilen: {sorted(unbekannt)}")
    return pd.DataFrame(
        {
            "stand": stand,
            "massnahme_nr": lang["massnahme_nr"],
            "massnahme": lang["massnahme"],
            "teilplan_nr": lang["teilplan_nr"],
            "amt_nr": lang["AMT"],
            "amt": lang["AMT_BEZ"],
            "dezernat": lang["DEZ_BEZ"].str.replace("Dezernat ", "", regex=False),
            "zeile_nr": zeile,
            "zeile": zeile.map(lambda z: INVEST_ZEILEN[z][0]),
            "richtung": zeile.map(lambda z: INVEST_ZEILEN[z][1]),
            "art": lang["ART"].map(INVEST_ART),
            "jahr": lang["jahr"],
            "typ": lang["typ"],
            "betrag_eur": lang["wert"].round(2),
            "bisher_bereitgestellt_eur": lang["BISHER_BEREITGESTELLT"].map(zahl).round(2),
        }
    )
