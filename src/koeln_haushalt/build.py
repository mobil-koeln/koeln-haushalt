"""Baut aus den Rohdaten in .cache/ die Tabellen in data/."""

from __future__ import annotations

import pandas as pd

from . import einlesen, pdf
from .config import AUSGABEN, DATA, PDF_BAENDE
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
    for band in PDF_BAENDE:
        text = pdf.text_aus_pdf(pdf_pfad(band.name), text_pfad(band.name))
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
    spalten = {"ergebnisplan": ["stand", "produktbereich_nr", "produktbereich", "teilplan_nr", "teilplan"],
               "aemter": ["stand", "dezernat", "amt_nr", "amt"]}
    for name, kopf in spalten.items():
        tabellen[name] = tabellen[name][kopf + ["zeile_nr", "zeile", "art", "jahr", "typ", "betrag_eur"]]
    tabellen["ueberblick"] = ueberblick(tabellen["ergebnisplan"])
    tabellen["kontrolle"] = kontrolle_tabelle(tabellen["ueberblick"], pd.DataFrame(kontrolle))
    return tabellen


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
