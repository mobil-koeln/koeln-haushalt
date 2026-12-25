"""Haushalt Köln – Streamlit-App zu den offenen Haushaltsdaten der Stadt Köln.

Läuft lokal mit `streamlit run streamlit_app.py` und auf GitHub Pages im Browser über stlite.
Liest nur die Tabellen aus data/, die `haushalt build` erzeugt.
"""

from __future__ import annotations

from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

DATA = Path(__file__).parent / "data"
REPO = "https://github.com/mobil-koeln/koeln-haushalt"
QUELLEN = {
    "HH 2016/2017": "https://www.offenedaten-koeln.de/dataset/haushaltsplan-2016-2017-stadt-koeln",
    "HH 2018": "https://www.offenedaten-koeln.de/dataset/haushaltsplan-koeln-2018",
}
ROT, GRAU, GRUEN = "#E2001A", "#8B949E", "#2DA44E"
# Achsen in Mio. € mit deutschem Tausenderpunkt (Vega-Ausdruck, läuft im Browser)
MIO_ACHSE = alt.Axis(labelExpr="replace(format(datum.value / 1e6, ',.0f'), ',', '.')")
JAHR_ACHSE = alt.X("jahr:O", title=None, axis=alt.Axis(labelAngle=0))

st.set_page_config(page_title="Haushalt Köln", page_icon="🏛️", layout="wide")


# ---------------------------------------------------------------------------- Daten


@st.cache_data
def lade(name: str) -> pd.DataFrame:
    dtypes = {"produktbereich_nr": str, "teilplan_nr": str, "amt_nr": str, "massnahme_nr": str}
    return pd.read_csv(DATA / f"{name}.csv", dtype=dtypes)


def beste_fassung(ueberblick: pd.DataFrame) -> pd.DataFrame:
    """Je Jahr die belastbarste Zahl: das Ist, sonst der Plan aus der neuesten Fassung."""
    df = ueberblick.assign(rang=(ueberblick["typ"] == "Ist").astype(int))
    df = df.sort_values(["jahr", "rang", "stand"]).groupby("jahr").tail(1)
    return df.drop(columns="rang").sort_values("jahr").reset_index(drop=True)


def mio(wert: float, nachkomma: int = 1) -> str:
    text = f"{wert / 1e6:,.{nachkomma}f}".replace(",", " ").replace(".", ",").replace(" ", ".")
    return f"{text} Mio. €"


def euro(wert: float) -> str:
    return f"{wert:,.0f} €".replace(",", ".")


def balken(df: pd.DataFrame, kategorie: str, wert: str, titel: str, farbe: str = ROT, limit: int | None = None):
    df = df.sort_values(wert, ascending=False)
    if limit:
        df = df.head(limit)
    df = df.assign(text=df[wert].map(mio))
    basis = alt.Chart(df).encode(
        y=alt.Y(f"{kategorie}:N", sort="-x", title=None, axis=alt.Axis(labelLimit=380)),
        x=alt.X(f"{wert}:Q", title=f"{titel} (Mio. €)", axis=MIO_ACHSE),
        tooltip=[alt.Tooltip(f"{kategorie}:N", title="Bereich"), alt.Tooltip("text:N", title=titel)],
    )
    chart = basis.mark_bar(color=farbe) + basis.mark_text(align="left", dx=4, color="#555").encode(text="text:N")
    return chart.properties(height=max(120, 26 * len(df)))


ueberblick = lade("ueberblick")
ergebnisplan = lade("ergebnisplan")
aemter = lade("aemter")
investitionen = lade("investitionen")
beste = beste_fassung(ueberblick)
jahre = beste["jahr"].tolist()

# ---------------------------------------------------------------------------- Kopf

st.title("Haushalt Köln")
st.markdown(
    "Woher hat die Stadt Köln ihr Geld, wofür gibt sie es aus und was investiert sie? Ein offenes Datenprodukt aus den "
    "Haushaltsplänen **2016/2017** und **2018**, die die Stadt als CSV im "
    "[Open-Data-Portal](https://www.offenedaten-koeln.de) veröffentlicht. "
    f"Code und Daten: [{REPO.removeprefix('https://')}]({REPO})."
)

with st.sidebar:
    st.header("Auswahl")
    jahr = st.selectbox("Jahr", jahre, index=jahre.index(2018) if 2018 in jahre else len(jahre) - 1)
    zeile = beste[beste["jahr"] == jahr].iloc[0]
    stand, typ = zeile["stand"], zeile["typ"]
    st.caption(f"Zahlen für {jahr}: **{typ}** aus dem Haushaltsplan **{stand.removeprefix('HH ')}**.")
    st.divider()
    st.caption(
        "**Ist** = Rechnungsergebnis, **Plan** = beschlossener Ansatz bzw. Planung für Folgejahre. "
        "Neuere Daten als der Haushaltsplan 2018 gibt es im Portal nicht als CSV."
    )

c1, c2, c3, c4 = st.columns(4)
c1.metric(f"Erträge {jahr}", mio(zeile["ertraege_eur"]))
c2.metric(f"Aufwendungen {jahr}", mio(zeile["aufwendungen_eur"]))
c3.metric(f"Jahresergebnis {jahr}", mio(zeile["ergebnis_eur"]), help="Erträge minus Aufwendungen (ordentliches und Finanzergebnis)")
c4.metric(f"Steuern {jahr}", mio(zeile["steuern_eur"]), help="Gewerbesteuer, Grundsteuer, Gemeindeanteil an Einkommen- und Umsatzsteuer u. a.")

tab_ueber, tab_wofuer, tab_aemter, tab_invest, tab_plan, tab_daten = st.tabs(
    ["Überblick", "Wofür", "Dezernate & Ämter", "Investitionen", "Plan & Ist", "Daten & Quellen"]
)

# ---------------------------------------------------------------------------- Überblick

with tab_ueber:
    st.subheader("Erträge und Aufwendungen je Jahr")
    lang = beste.melt(
        id_vars=["jahr", "typ", "stand"], value_vars=["ertraege_eur", "aufwendungen_eur"], var_name="art", value_name="eur"
    )
    lang["art"] = lang["art"].map({"ertraege_eur": "Erträge", "aufwendungen_eur": "Aufwendungen"})
    lang["text"] = lang["eur"].map(mio)
    chart = (
        alt.Chart(lang)
        .mark_bar()
        .encode(
            x=JAHR_ACHSE,
            xOffset="art:N",
            y=alt.Y("eur:Q", title="Mio. €", axis=MIO_ACHSE),
            color=alt.Color("art:N", title=None, scale=alt.Scale(domain=["Erträge", "Aufwendungen"], range=[GRUEN, ROT])),
            opacity=alt.Opacity("typ:N", title=None, sort=["Ist", "Plan"], scale=alt.Scale(domain=["Ist", "Plan"], range=[1.0, 0.5])),
            tooltip=["jahr:O", "art:N", "typ:N", alt.Tooltip("text:N", title="Betrag"), alt.Tooltip("stand:N", title="Fassung")],
        )
        .properties(height=340)
    )
    st.altair_chart(chart, width="stretch")

    ergebnis = beste.assign(text=beste["ergebnis_eur"].map(mio), vorzeichen=beste["ergebnis_eur"] >= 0)
    chart = (
        alt.Chart(ergebnis)
        .mark_bar()
        .encode(
            x=JAHR_ACHSE,
            y=alt.Y("ergebnis_eur:Q", title="Jahresergebnis (Mio. €)", axis=MIO_ACHSE),
            color=alt.Color("vorzeichen:N", legend=None, scale=alt.Scale(domain=[True, False], range=[GRUEN, ROT])),
            opacity=alt.Opacity("typ:N", title=None, sort=["Ist", "Plan"], scale=alt.Scale(domain=["Ist", "Plan"], range=[1.0, 0.5])),
            tooltip=["jahr:O", "typ:N", alt.Tooltip("text:N", title="Ergebnis"), alt.Tooltip("stand:N", title="Fassung")],
        )
        .properties(height=220)
    )
    st.altair_chart(chart, width="stretch")
    st.caption(
        "Je Jahr das Ist, wenn vorhanden, sonst der Plan aus der neuesten Fassung (blass). Interne Leistungsbeziehungen "
        "zwischen Ämtern sind herausgerechnet, sie heben sich stadtweit auf."
    )

    with st.expander("Tabelle"):
        tabelle = beste.rename(
            columns={
                "jahr": "Jahr", "typ": "Typ", "stand": "Fassung", "ertraege_eur": "Erträge (€)",
                "aufwendungen_eur": "Aufwendungen (€)", "ergebnis_eur": "Ergebnis (€)", "steuern_eur": "Steuern (€)",
            }
        )
        st.dataframe(tabelle, hide_index=True, width="stretch")

# ---------------------------------------------------------------------------- Wofür

def auswahl_jahr(df: pd.DataFrame) -> pd.DataFrame:
    return df[(df["stand"] == stand) & (df["jahr"] == jahr) & (df["typ"] == typ)]


def netto(df: pd.DataFrame, gruppe: list[str]) -> pd.DataFrame:
    """Aufwendungen, Erträge und Zuschussbedarf (Aufwand minus Ertrag, inkl. interner Leistungen) je Gruppe."""
    df = df.assign(
        aufwand=df["betrag_eur"].where(df["art"] == "Aufwand", 0),
        ertrag=df["betrag_eur"].where(df["art"] == "Ertrag", 0),
        intern=df["betrag_eur"].where(df["art"] == "Intern", 0),
    )
    summe = df.groupby(gruppe, as_index=False)[["aufwand", "ertrag", "intern"]].sum()
    summe["zuschuss"] = summe["aufwand"] + summe["intern"] - summe["ertrag"]
    return summe


MASSE = {
    "Aufwendungen": ("aufwand", ROT),
    "Erträge": ("ertrag", GRUEN),
    "Zuschussbedarf (Aufwand − Ertrag)": ("zuschuss", "#6E40C9"),
}

with tab_wofuer:
    st.subheader(f"Nach Produktbereich, {jahr} ({typ})")
    mass = st.radio("Maß", list(MASSE), horizontal=True, key="mass_pb")
    spalte, farbe = MASSE[mass]
    daten = auswahl_jahr(ergebnisplan)
    pb = netto(daten, ["produktbereich_nr", "produktbereich"])
    pb["bereich"] = pb["produktbereich_nr"] + " " + pb["produktbereich"]
    st.altair_chart(balken(pb[pb[spalte] > 0], "bereich", spalte, mass, farbe), width="stretch")
    if spalte == "zuschuss":
        st.caption(
            "Der Zuschussbedarf zeigt, was ein Bereich netto aus allgemeinen Mitteln braucht. Die Allgemeine "
            "Finanzwirtschaft (16) mit den Steuern ist der große Überschussbereich und erscheint deshalb nicht."
        )

    st.markdown("#### Teilpläne eines Produktbereichs")
    bereiche = pb.sort_values("produktbereich_nr")["bereich"].tolist()
    gewaehlt = st.selectbox("Produktbereich", bereiche, index=bereiche.index(next(b for b in bereiche if b.startswith("05"))))
    nr = gewaehlt.split(" ", 1)[0]
    tp = netto(daten[daten["produktbereich_nr"] == nr], ["teilplan_nr", "teilplan"])
    tp["bereich"] = tp["teilplan_nr"] + " " + tp["teilplan"]
    st.altair_chart(balken(tp[tp[spalte] > 0], "bereich", spalte, mass, farbe), width="stretch")

    st.markdown("#### Woher das Geld kommt und wohin es geht: Arten")
    links, rechts = st.columns(2)
    arten = daten[daten["art"] != "Intern"].groupby(["art", "zeile"], as_index=False)["betrag_eur"].sum()
    with links:
        st.altair_chart(balken(arten[arten["art"] == "Ertrag"], "zeile", "betrag_eur", "Erträge", GRUEN), width="stretch")
    with rechts:
        st.altair_chart(balken(arten[arten["art"] == "Aufwand"], "zeile", "betrag_eur", "Aufwendungen", ROT), width="stretch")

# ---------------------------------------------------------------------------- Ämter

with tab_aemter:
    st.subheader(f"Nach Dezernat und Amt, {jahr} ({typ})")
    mass_a = st.radio("Maß", list(MASSE), horizontal=True, key="mass_amt")
    spalte_a, farbe_a = MASSE[mass_a]
    daten_a = auswahl_jahr(aemter)
    dez = netto(daten_a, ["dezernat"])
    dez["bereich"] = "Dezernat " + dez["dezernat"]
    st.altair_chart(balken(dez[dez[spalte_a] > 0], "bereich", spalte_a, mass_a, farbe_a), width="stretch")
    amt = netto(daten_a, ["dezernat", "amt_nr", "amt"])
    amt["bereich"] = amt["amt_nr"] + " " + amt["amt"]
    st.markdown("#### Die 25 größten Ämter")
    st.altair_chart(balken(amt[amt[spalte_a] > 0], "bereich", spalte_a, mass_a, farbe_a, limit=25), width="stretch")
    with st.expander("Alle Ämter als Tabelle"):
        st.dataframe(
            amt.sort_values("aufwand", ascending=False)[["dezernat", "amt_nr", "amt", "aufwand", "ertrag", "zuschuss"]].rename(
                columns={"dezernat": "Dezernat", "amt_nr": "Nr.", "amt": "Amt", "aufwand": "Aufwendungen (€)",
                         "ertrag": "Erträge (€)", "zuschuss": "Zuschussbedarf (€)"}
            ),
            hide_index=True,
            width="stretch",
        )

# ---------------------------------------------------------------------------- Investitionen

with tab_invest:
    st.subheader("Investitionsmaßnahmen")
    st.markdown(
        "Einzelmaßnahmen über der Wertgrenze aus dem Teilfinanzplan: Baumaßnahmen, Grundstücke und Ausstattung. "
        "Gezeigt sind die **Ansätze** (Plan) bzw. das Ist; Verpflichtungsermächtigungen sind herausgerechnet."
    )
    inv_stand = st.radio("Fassung", sorted(investitionen["stand"].unique()), index=1, horizontal=True)
    inv = investitionen[(investitionen["stand"] == inv_stand) & (investitionen["art"] == "Ansatz")]
    inv_jahre = sorted(inv["jahr"].unique())
    inv_jahr = st.select_slider("Jahr", inv_jahre, value=jahr if jahr in inv_jahre else inv_jahre[1])
    auszahlung = inv[(inv["jahr"] == inv_jahr) & (inv["richtung"] == "Auszahlung")]
    einzahlung = inv[(inv["jahr"] == inv_jahr) & (inv["richtung"] == "Einzahlung")]
    t = auszahlung["typ"].iloc[0] if len(auszahlung) else "Plan"
    i1, i2, i3 = st.columns(3)
    i1.metric(f"Investive Auszahlungen {inv_jahr} ({t})", mio(auszahlung["betrag_eur"].sum()))
    i2.metric("davon Baumaßnahmen", mio(auszahlung.loc[auszahlung["zeile_nr"] == 4, "betrag_eur"].sum()))
    i3.metric("Investive Einzahlungen", mio(einzahlung["betrag_eur"].sum()), help="vor allem Fördermittel von Bund und Land")

    je_amt = auszahlung.groupby("amt", as_index=False)["betrag_eur"].sum()
    st.markdown("#### Auszahlungen je Amt")
    st.altair_chart(balken(je_amt, "amt", "betrag_eur", "Auszahlungen", ROT, limit=15), width="stretch")

    st.markdown("#### Größte Maßnahmen")
    suche = st.text_input("Suche nach Maßnahme oder Amt", placeholder="z. B. Schule, Brücke, Oper, Radweg")
    je_massnahme = auszahlung.groupby(["massnahme_nr", "massnahme", "amt"], as_index=False).agg(
        betrag_eur=("betrag_eur", "sum"), bisher_bereitgestellt_eur=("bisher_bereitgestellt_eur", "max")
    )
    if suche:
        maske = je_massnahme["massnahme"].str.contains(suche, case=False, regex=False) | je_massnahme["amt"].str.contains(
            suche, case=False, regex=False
        )
        je_massnahme = je_massnahme[maske]
        st.caption(f"{len(je_massnahme)} Maßnahmen, zusammen {mio(je_massnahme['betrag_eur'].sum())}")
    st.dataframe(
        je_massnahme.sort_values("betrag_eur", ascending=False).rename(
            columns={"massnahme_nr": "Nr.", "massnahme": "Maßnahme", "amt": "Amt",
                     "betrag_eur": f"Auszahlung {inv_jahr} (€)", "bisher_bereitgestellt_eur": "bisher bereitgestellt (€)"}
        ),
        hide_index=True,
        width="stretch",
        column_config={
            f"Auszahlung {inv_jahr} (€)": st.column_config.NumberColumn(format="%.0f"),
            "bisher bereitgestellt (€)": st.column_config.NumberColumn(format="%.0f"),
        },
    )

    st.markdown("#### Verlauf einer Maßnahme")
    namen = (
        inv.groupby(["massnahme_nr", "massnahme"], as_index=False)["betrag_eur"].sum().sort_values("betrag_eur", ascending=False)
    )
    optionen = (namen["massnahme_nr"] + " " + namen["massnahme"]).tolist()
    wahl = st.selectbox("Maßnahme", optionen)
    verlauf = investitionen[
        (investitionen["massnahme_nr"] == wahl.split(" ", 1)[0]) & (investitionen["art"] == "Ansatz")
    ].groupby(["stand", "jahr", "typ", "richtung"], as_index=False)["betrag_eur"].sum()
    if len(verlauf):
        chart = (
            alt.Chart(verlauf)
            .mark_line(point=True)
            .encode(
                x=JAHR_ACHSE,
                y=alt.Y("betrag_eur:Q", title="Mio. €", axis=MIO_ACHSE),
                color=alt.Color("stand:N", title="Fassung", scale=alt.Scale(range=[GRAU, ROT])),
                strokeDash=alt.StrokeDash("richtung:N", title=None),
                tooltip=["stand:N", "jahr:O", "typ:N", "richtung:N", alt.Tooltip("betrag_eur:Q", format=",.0f", title="Mio. €")],
            )
            .properties(height=260)
        )
        st.altair_chart(chart, width="stretch")
        st.caption("Zwei Linien je Jahr zeigen, wie die Planung zwischen den Fassungen geändert wurde.")

# ---------------------------------------------------------------------------- Plan & Ist

with tab_plan:
    st.subheader("Plan gegen Ist 2016")
    st.markdown(
        "Der Haushaltsplan 2016/2017 enthält den **Plan 2016**, der Haushaltsplan 2018 das **Ist 2016**. "
        "Der Vergleich zeigt, wo die Stadt anders gewirtschaftet hat als geplant."
    )
    plan = ergebnisplan[(ergebnisplan["stand"] == "HH 2016/2017") & (ergebnisplan["jahr"] == 2016)]
    ist = ergebnisplan[(ergebnisplan["stand"] == "HH 2018") & (ergebnisplan["jahr"] == 2016)]
    gruppe = ["produktbereich_nr", "produktbereich"]
    vergleich = netto(plan, gruppe).merge(netto(ist, gruppe), on=gruppe, suffixes=("_plan", "_ist"))
    p1, p2, p3 = st.columns(3)
    for spalte_v, titel, ziel in [("ertrag", "Erträge", p1), ("aufwand", "Aufwendungen", p2)]:
        diff = vergleich[f"{spalte_v}_ist"].sum() - vergleich[f"{spalte_v}_plan"].sum()
        ziel.metric(f"{titel} 2016 (Ist)", mio(vergleich[f"{spalte_v}_ist"].sum()), delta=f"{mio(diff)} gegenüber Plan",
                    delta_color="normal" if spalte_v == "ertrag" else "inverse")
    u_plan = ueberblick[(ueberblick["stand"] == "HH 2016/2017") & (ueberblick["jahr"] == 2016)]["ergebnis_eur"].iloc[0]
    u_ist = ueberblick[(ueberblick["stand"] == "HH 2018") & (ueberblick["jahr"] == 2016)]["ergebnis_eur"].iloc[0]
    p3.metric("Jahresergebnis 2016 (Ist)", mio(u_ist), delta=f"{mio(u_ist - u_plan)} gegenüber Plan")

    vergleich["bereich"] = vergleich["produktbereich_nr"] + " " + vergleich["produktbereich"]
    vergleich["abweichung"] = vergleich["zuschuss_ist"] - vergleich["zuschuss_plan"]
    vergleich["text"] = vergleich["abweichung"].map(mio)
    chart = (
        alt.Chart(vergleich)
        .mark_bar()
        .encode(
            y=alt.Y("bereich:N", sort="x", title=None, axis=alt.Axis(labelLimit=380)),
            x=alt.X("abweichung:Q", title="Zuschussbedarf: Ist minus Plan (Mio. €)", axis=MIO_ACHSE),
            color=alt.condition("datum.abweichung > 0", alt.value(ROT), alt.value(GRUEN)),
            tooltip=["bereich:N", alt.Tooltip("text:N", title="Abweichung")],
        )
        .properties(height=26 * len(vergleich))
    )
    st.altair_chart(chart, width="stretch")
    st.caption("Rot: Bereich hat netto mehr gebraucht als geplant. Grün: weniger gebraucht oder mehr eingenommen.")

    st.subheader("Wie sich die Planung verändert hat")
    st.markdown("Für 2017 bis 2020 gibt es Planzahlen aus beiden Fassungen. Hier das geplante Jahresergebnis im Vergleich.")
    gemeinsam = ueberblick[(ueberblick["typ"] == "Plan") & ueberblick["jahr"].between(2017, 2020)]
    chart = (
        alt.Chart(gemeinsam.assign(text=gemeinsam["ergebnis_eur"].map(mio)))
        .mark_bar()
        .encode(
            x=JAHR_ACHSE,
            xOffset="stand:N",
            y=alt.Y("ergebnis_eur:Q", title="geplantes Jahresergebnis (Mio. €)", axis=MIO_ACHSE),
            color=alt.Color("stand:N", title="Fassung", scale=alt.Scale(range=[GRAU, ROT])),
            tooltip=["jahr:O", "stand:N", alt.Tooltip("text:N", title="Ergebnis")],
        )
        .properties(height=260)
    )
    st.altair_chart(chart, width="stretch")

# ---------------------------------------------------------------------------- Daten

with tab_daten:
    st.subheader("Daten herunterladen")
    beschreibung = {
        "ueberblick": "Erträge, Aufwendungen, Jahresergebnis und Steuern der ganzen Stadt je Fassung und Jahr",
        "ergebnisplan": "Teilergebnispläne: Betrag je Produktbereich, Teilplan, Ertrags-/Aufwandsart und Jahr",
        "aemter": "dieselben Zahlen je Dezernat und Amt",
        "investitionen": "Investitionsmaßnahmen über der Wertgrenze je Finanzplanzeile und Jahr",
    }
    for name, text in beschreibung.items():
        # Links statt st.download_button: Der Download-Button scheitert unter stlite im Browser.
        st.markdown(f"* [**{name}.csv**]({REPO}/raw/main/data/{name}.csv): {text}")

    st.subheader("Quellen und Lizenz")
    st.markdown(
        "\n".join(f"* [{stand_q}]({url})" for stand_q, url in QUELLEN.items())
        + "\n\nDaten: Stadt Köln, [Datenlizenz Deutschland – Zero – Version 2.0](https://www.govdata.de/dl-de/zero-2-0). "
        f"Aufbereitung und App: [mobil-koeln/koeln-haushalt]({REPO}), MIT-Lizenz."
    )
    st.subheader("Was man wissen sollte")
    st.markdown(
        "* Beträge sind Euro. **Erträge und Aufwendungen sind positiv** angegeben; in den Rohdaten der Stadt stehen "
        "Erträge mit Minuszeichen.\n"
        "* Ein **Ist** gibt es nur für 2014 (HH 2016/2017) und 2016 (HH 2018). Alle anderen Jahre sind Planzahlen.\n"
        "* Die Stadt veröffentlicht neuere Haushaltspläne nur als PDF, nicht als CSV. Deshalb endet die Reihe mit der "
        "Planung bis 2021.\n"
        "* **Interne Leistungsbeziehungen** (Zeile 27) sind Verrechnungen zwischen Ämtern. Sie fließen in den "
        "Zuschussbedarf eines Bereichs ein, nicht aber in die Summen der ganzen Stadt."
    )
