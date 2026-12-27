"""Baut aus den Rohdaten in .cache/ die Tabellen in data/."""

from __future__ import annotations

import re

import pandas as pd

from . import einlesen, finanzplan, pdf, steckbrief
from .config import AUSGABEN, DATA, ERTRAG_ZEILEN, PDF_BAENDE
from .quellen import cache_pfad, pdf_pfad, text_pfad


def ueberblick(ergebnisplan: pd.DataFrame) -> pd.DataFrame:
    """Erträge, Aufwendungen und Jahresergebnis der ganzen Stadt je Fassung, Jahr und Typ (Ist/Plan)."""
    summe = (
        ergebnisplan[ergebnisplan["art"] != "Intern"]
        .pivot_table(index=["stand", "jahr", "typ"], columns="art", values="betrag_eur", aggfunc="sum")
        .reset_index()
        .rename(columns={"Ertrag": "ertraege_eur", "Aufwand": "aufwendungen_eur"})
    )
    steuern = (
        ergebnisplan[ergebnisplan["zeile_nr"] == 1]
        .groupby(["stand", "jahr", "typ"], as_index=False)["betrag_eur"]
        .sum()
        .rename(columns={"betrag_eur": "steuern_eur"})
    )
    summe = summe.merge(steuern, on=["stand", "jahr", "typ"], how="left").fillna({"steuern_eur": 0})
    summe["ergebnis_eur"] = summe["ertraege_eur"] - summe["aufwendungen_eur"]
    summe.columns.name = None
    spalten = ["stand", "jahr", "typ", "ertraege_eur", "aufwendungen_eur", "ergebnis_eur", "steuern_eur"]
    return summe[spalten].sort_values(["stand", "jahr"]).round(2).reset_index(drop=True)


def bauen() -> dict[str, pd.DataFrame]:
    teile: dict[str, list[pd.DataFrame]] = {"ergebnisplan": [], "aemter": [], "investitionen": []}
    for ausgabe in AUSGABEN:
        teile["ergebnisplan"].append(einlesen.ergebnisplan(cache_pfad(ausgabe.ergebnisplan), ausgabe.stand, "produkt"))
        teile["aemter"].append(einlesen.ergebnisplan(cache_pfad(ausgabe.aemter), ausgabe.stand, "amt"))
        teile["investitionen"].append(einlesen.investitionen(cache_pfad(ausgabe.investitionen), ausgabe.stand))
    hinweise = []
    kontrolle = []
    band3: list[steckbrief.Eintrag] = []
    erlaeuterungen = []
    for band in PDF_BAENDE:
        text = pdf.text_aus_pdf(pdf_pfad(band.name), text_pfad(band.name))
        if "ziele" in band.inhalt:
            band3 += steckbrief.lies_band(text)
            print(f"{band.stand}: {band.name}: Band 3 gelesen")
            continue
        if "produkt" in band.inhalt:
            invest, invest_hinweise = finanzplan.investitionen(text)
            teile["investitionen"].append(invest.assign(stand=band.stand))
            hinweise += [f"{band.stand} ({band.name}) Investitionen: {h}" for h in invest_hinweise]
            erlaeuterungen.append(finanzplan.erlaeuterungen(text, pdf_pfad(band.name)).assign(stand=band.stand))
        gelesen = pdf.lies_text(text, band.inhalt)
        print(f"{band.stand}: {band.name}: {len(gelesen)} Teilergebnispläne")
        for art, ziel in (("produkt", "ergebnisplan"), ("amt", "aemter")):
            if art in band.inhalt:
                teile[ziel].append(pdf.als_tabelle(gelesen, band.stand, art).drop(columns="seite"))
        hinweise += [f"{band.stand} ({band.name}) {h}" for t in gelesen for h in t.hinweise]
        if "produkt" in band.inhalt and not any(k["stand"] == band.stand for k in kontrolle):
            kontrolle += [{"stand": band.stand, "jahr": j, "jahresergebnis_amtlich_eur": float(w)} for j, _, w in pdf.gesamtergebnis(text)]
    for h in hinweise:
        print("Hinweis:", h)
    tabellen = {name: pd.concat(dfs, ignore_index=True) for name, dfs in teile.items()}
    # Nullzeilen tragen nichts bei und machen die Dateien nur größer.
    tabellen = {name: df[df["betrag_eur"] != 0].reset_index(drop=True) for name, df in tabellen.items()}
    tabellen["investitionen"]["teilplan_nr"] = tabellen["investitionen"]["teilplan_nr"].astype(str).str.zfill(4)
    # Der Haushalt 2025/2026 besteht aus zwei PDFs, die beide die Maßnahmen aufführen. Bei einigen weicht nur der bisher
    # bereitgestellte Betrag ab; dann gilt der erste Teil.
    invest = tabellen["investitionen"]
    doppelt = invest.duplicated([s for s in invest.columns if s != "bisher_bereitgestellt_eur"])
    tabellen["investitionen"] = invest[~doppelt]
    spalten = {"ergebnisplan": ["stand", "produktbereich_nr", "produktbereich", "teilplan_nr", "teilplan"],
               "aemter": ["stand", "dezernat", "amt_nr", "amt"]}
    for name, kopf in spalten.items():
        tabellen[name] = tabellen[name][kopf + ["zeile_nr", "zeile", "art", "jahr", "typ", "betrag_eur"]]
    tabellen["ueberblick"] = ueberblick(tabellen["ergebnisplan"])
    tabellen["steckbriefe"], tabellen["kennzahlen"] = steckbrief.tabellen(band3)
    erl = pd.concat(erlaeuterungen, ignore_index=True)
    tabellen["posten"] = posten_tabelle(erl)
    tabellen["erlaeuterungen"] = erl.drop(columns="posten")
    tabellen["kontrolle"] = kontrolle_tabelle(tabellen["ueberblick"], pd.DataFrame(kontrolle))
    return tabellen


GEMEINSCHAFTSSTEUERN = ("Einkommensteuer", "Umsatzsteuer", "Familienleistungsausgleich")


def quelle(plan: str, zeile_nr: int, posten: str) -> str:
    """Grobe Herkunft eines Ertragspostens, nach Zeile und Bezeichnung."""
    if plan != "Teilergebnisplan" or zeile_nr not in ERTRAG_ZEILEN:
        return ""
    if zeile_nr == 1:
        return "Anteil an Bundes-/Landessteuern" if any(w in posten for w in GEMEINSCHAFTSSTEUERN) else "Eigene Steuern"
    if zeile_nr == 2:
        if re.search(r"\bBund|Bundes", posten):
            return "Bund"
        if re.search(r"\bEU\b|Europ", posten):
            return "EU"
        if re.search(r"Land|Schlüsselzuweisung|GFG|pauschale|LuKIFG|Belastungsausgleich", posten):
            return "Land NRW"
        return "Sonstige Zuwendungen"
    return {4: "Gebühren und Entgelte", 5: "Gebühren und Entgelte", 6: "Kostenerstattungen",
            19: "Finanzerträge"}.get(zeile_nr, "Sonstige Erträge")


def posten_tabelle(erl: pd.DataFrame) -> pd.DataFrame:
    """Einzelposten aus den Tabellen der Erläuterungen (z. B. Gewerbesteuer, Schlüsselzuweisungen)."""
    zeilen = [
        {"stand": r.stand, "teilplan_nr": r.teilplan_nr, "plan": r.plan, "zeile_nr": r.zeile_nr, **p}
        for r in erl.itertuples() for p in r.posten
    ]
    df = pd.DataFrame(zeilen).rename(columns={"wert": "betrag_eur"})
    # Summen- und Zwischensummenzeilen der Tabellen würden doppelt zählen
    summe = df["posten"].str.contains(r"^(?:Zwischen)?[Ss]umme\b|\b(?:Summe|Gesamtsumme|Insgesamt|insgesamt)\b|^Gesamt\b|\bSUMME\b|^$", regex=True)
    df = df[~summe & (df["betrag_eur"] != 0)].drop_duplicates(["stand", "teilplan_nr", "plan", "zeile_nr", "posten", "jahr", "betrag_eur"])
    df["quelle"] = [quelle(a, b, c) for a, b, c in zip(df["plan"], df["zeile_nr"], df["posten"], strict=True)]
    return df.reset_index(drop=True)


def kontrolle_tabelle(ueberblick_: pd.DataFrame, amtlich: pd.DataFrame) -> pd.DataFrame:
    """Jahresergebnis laut Gesamtergebnisplan der Stadt gegen die Summe der eingelesenen Teilergebnispläne."""
    df = amtlich.merge(ueberblick_[["stand", "jahr", "typ", "ergebnis_eur"]], on=["stand", "jahr"], how="left")
    df = df.rename(columns={"ergebnis_eur": "jahresergebnis_teilplaene_eur"})
    df["differenz_eur"] = (df["jahresergebnis_teilplaene_eur"] - df["jahresergebnis_amtlich_eur"]).round(2)
    return df[["stand", "jahr", "typ", "jahresergebnis_amtlich_eur", "jahresergebnis_teilplaene_eur", "differenz_eur"]]


def schreiben(tabellen: dict[str, pd.DataFrame]) -> None:
    DATA.mkdir(exist_ok=True)
    for name, df in tabellen.items():
        ziel = DATA / f"{name}.csv"
        df.to_csv(ziel, index=False, lineterminator="\n")
        print(f"geschrieben: data/{name}.csv ({len(df):,} Zeilen)".replace(",", "."))
