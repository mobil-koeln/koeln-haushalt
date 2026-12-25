"""Baut aus den Rohdaten in .cache/ die Tabellen in data/."""

from __future__ import annotations

import pandas as pd

from . import einlesen
from .config import AUSGABEN, DATA
from .quellen import cache_pfad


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
    tabellen = {name: pd.concat(dfs, ignore_index=True) for name, dfs in teile.items()}
    # Nullzeilen tragen nichts bei und machen die Dateien nur größer.
    tabellen = {name: df[df["betrag_eur"] != 0].reset_index(drop=True) for name, df in tabellen.items()}
    tabellen["ueberblick"] = ueberblick(tabellen["ergebnisplan"])
    return tabellen


def schreiben(tabellen: dict[str, pd.DataFrame]) -> None:
    DATA.mkdir(exist_ok=True)
    for name, df in tabellen.items():
        ziel = DATA / f"{name}.csv"
        df.to_csv(ziel, index=False, lineterminator="\n")
        print(f"geschrieben: data/{name}.csv ({len(df):,} Zeilen)".replace(",", "."))
