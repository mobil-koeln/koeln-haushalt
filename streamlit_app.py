"""Haushalt Köln – Dashboard zu den offenen Haushaltsdaten der Stadt Köln.

Läuft lokal mit `streamlit run streamlit_app.py` und auf GitHub Pages im Browser über stlite.
Liest nur die Tabellen aus data/, die `haushalt build` erzeugt (auf der Website gzip-komprimiert).
"""

from __future__ import annotations

import gzip
import html
import io
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

DATA = Path(__file__).parent / "data"
REPO = "https://github.com/mobil-koeln/koeln-haushalt"
PDF_SEITE = "https://www.stadt-koeln.de/artikel/60791/index.html"
QUELLEN = {
    "Haushaltsplan 2016/2017 (CSV)": "https://www.offenedaten-koeln.de/dataset/haushaltsplan-2016-2017-stadt-koeln",
    "Haushaltsplan 2018 (CSV)": "https://www.offenedaten-koeln.de/dataset/haushaltsplan-koeln-2018",
    "Haushaltspläne 2019 bis 2027/2028 (PDF, Band 1 bis 3)": PDF_SEITE,
}
TYPEN = ["Ist", "Ist (vorläufig)", "Plan"]
TYP_DECKKRAFT = alt.Scale(domain=TYPEN, range=[1.0, 0.8, 0.45])
ERTRAG, AUFWAND, LILA, TEXT2 = "#257de0", "#E2001A", "#6a4ce2", "#5f6b7a"
# Referenzpalette (geprüft auf Farbfehlsichtigkeit, feste Reihenfolge, immer mit Textlabel daneben)
KATEGORIEN = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#8b95a1"]
MIO_ACHSE = alt.Axis(labelExpr="replace(format(datum.value / 1e6, ',.0f'), ',', '.')")
JAHR_ACHSE = alt.X("jahr:O", title=None, axis=alt.Axis(labelAngle=0))

st.set_page_config(page_title="Haushalt Köln", page_icon="🏛️", layout="wide")

st.markdown(
    """
<style>
.stApp { background: #f5f6f8; }
[data-testid="stSidebar"] { background: #ffffff; border-right: 1px solid #e6e8eb; }
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 3.2rem; max-width: 1320px; }
[class*="st-key-karte"] {
  background: #ffffff; border: 1px solid #e6e8eb; border-radius: 14px;
  padding: 1.1rem 1.25rem 1rem; box-shadow: 0 1px 2px rgba(16,24,40,.04);
}
.kopf-titel { font-size: 1.85rem; font-weight: 700; letter-spacing: -.01em; margin: 0; color: #111827; }
.kopf-unter { color: #5f6b7a; margin: .15rem 0 1rem; font-size: .98rem; }
.pill { display: inline-block; background: #eef2f7; color: #344054; border-radius: 999px;
        padding: .12rem .6rem; font-size: .78rem; font-weight: 600; margin-right: .35rem; }
.pill.ist { background: #e6f4ea; color: #146c2e; }
.pill.plan { background: #eef2ff; color: #3538cd; }
.karte-titel { font-size: .95rem; font-weight: 650; color: #111827; margin-bottom: .1rem; }
.karte-unter { font-size: .8rem; color: #5f6b7a; margin-bottom: .7rem; }
.kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: .75rem; margin: .2rem 0 1rem; }
.kpi { background: #fff; border: 1px solid #e6e8eb; border-radius: 14px; padding: .85rem 1rem; }
.kpi-label { font-size: .74rem; color: #5f6b7a; text-transform: uppercase; letter-spacing: .04em; font-weight: 600; }
.kpi-wert { font-size: 1.5rem; font-weight: 700; color: #111827; margin-top: .15rem; white-space: nowrap; }
.kpi-sub { font-size: .78rem; color: #5f6b7a; margin-top: .1rem; }
.kpi-sub.gut { color: #146c2e; } .kpi-sub.schlecht { color: #b42318; }
.liste { display: flex; flex-direction: column; gap: .55rem; }
.liste-zeile { display: grid; grid-template-columns: 1fr auto 3.2rem; column-gap: .75rem; align-items: baseline; }
.liste-name { font-size: .88rem; color: #111827; overflow: hidden; text-overflow: ellipsis; }
.liste-name small { display: block; color: #5f6b7a; font-size: .74rem; line-height: 1.25; }
.liste-wert { font-size: .88rem; font-weight: 600; color: #111827; white-space: nowrap; text-align: right; }
.liste-anteil { font-size: .78rem; color: #5f6b7a; text-align: right; }
.liste-bar { grid-column: 1 / -1; height: 6px; background: #f0f2f5; border-radius: 3px; margin-top: .25rem; }
.liste-bar > div { height: 6px; border-radius: 3px; }
.stapel { display: flex; height: 14px; border-radius: 7px; overflow: hidden; gap: 2px; margin: .2rem 0 .9rem; }
.feld-label { font-size: .74rem; color: #5f6b7a; text-transform: uppercase; letter-spacing: .04em; font-weight: 600; margin-top: .6rem; }
.feld-text { font-size: .92rem; color: #1f2937; }
.hinweis { font-size: .78rem; color: #5f6b7a; margin-top: .5rem; }
</style>
""",
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------- Daten

DTYPES = {"produktbereich_nr": str, "teilplan_nr": str, "amt_nr": str, "massnahme_nr": str, "produkt_nr": str}


@st.cache_data
def lade(name: str) -> pd.DataFrame:
    """Liest data/<name>.csv; auf der Website liegt die Datei gzip-komprimiert als .csv.gz."""
    gz = DATA / f"{name}.csv.gz"
    if gz.exists():
        roh = gz.read_bytes()
        # Liefert der Server die Datei schon entpackt aus (Content-Encoding), ist sie reiner Text
        quelle = io.BytesIO(gzip.decompress(roh) if roh[:2] == b"\x1f\x8b" else roh)
    else:
        quelle = DATA / f"{name}.csv"
    df = pd.read_csv(quelle, dtype=DTYPES)
    for spalte in ("produkt_nr", "amt_nr"):
        if spalte in df:
            df[spalte] = df[spalte].fillna("")
    return df


def rang(typ: pd.Series) -> pd.Series:
    return typ.map({"Ist": 2, "Ist (vorläufig)": 1}).fillna(0)


def beste_fassung(ueberblick: pd.DataFrame) -> pd.DataFrame:
    """Je Jahr die belastbarste Zahl: das Ist, sonst das vorläufige Ist, sonst der Plan aus der neuesten Fassung."""
    df = ueberblick.assign(rang=rang(ueberblick["typ"]))
    df = df.sort_values(["jahr", "rang", "stand"]).groupby("jahr").tail(1)
    return df.drop(columns="rang").sort_values("jahr").reset_index(drop=True)


def mio(wert: float, nachkomma: int = 1) -> str:
    text = f"{wert / 1e6:,.{nachkomma}f}".replace(",", " ").replace(".", ",").replace(" ", ".")
    return f"{text} Mio. €"


def zahl(wert: float) -> str:
    if abs(wert - round(wert)) < 1e-9:
        return f"{wert:,.0f}".replace(",", ".")
    return f"{wert:,.2f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def prozent(anteil: float) -> str:
    return f"{anteil * 100:.1f} %".replace(".", ",")


def kurz(stand: str | None) -> str:
    return (stand or "").removeprefix("HH ")


ueberblick = lade("ueberblick")
ergebnisplan = lade("ergebnisplan")
beste = beste_fassung(ueberblick)
jahre = beste["jahr"].tolist()
# Namen aus der neuesten Fassung, in der eine Nummer vorkommt
TP_NAME = ergebnisplan.sort_values("stand").drop_duplicates("teilplan_nr", keep="last").set_index("teilplan_nr")["teilplan"]
PB_NAME = ergebnisplan.sort_values("stand").drop_duplicates("produktbereich_nr", keep="last").set_index(
    "produktbereich_nr")["produktbereich"]


@st.cache_data
def beste_zeilen(name: str) -> pd.DataFrame:
    """Teilpläne mit der belastbarsten Fassung je Jahr (für Zeitreihen)."""
    return lade(name).merge(beste[["jahr", "stand", "typ"]], on=["jahr", "stand", "typ"])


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


# ---------------------------------------------------------------------------- Bausteine


def kopf(titel: str, unter: str) -> None:
    st.markdown(f'<p class="kopf-titel">{html.escape(titel)}</p><p class="kopf-unter">{unter}</p>', unsafe_allow_html=True)


def pill(typ: str, stand: str) -> str:
    klasse = "ist" if typ.startswith("Ist") else "plan"
    return f'<span class="pill {klasse}">{html.escape(typ)}</span><span class="pill">Haushaltsplan {kurz(stand)}</span>'


_zaehler = {"n": 0}


def karte(titel: str = "", unter: str = ""):
    """Weiße Karte im Dashboard-Stil; Inhalt per `with karte(...):`."""
    _zaehler["n"] += 1
    box = st.container(key=f"karte_{_zaehler['n']}")
    if titel:
        box.markdown(
            f'<div class="karte-titel">{html.escape(titel)}</div>' + (f'<div class="karte-unter">{unter}</div>' if unter else ""),
            unsafe_allow_html=True,
        )
    return box


def kpis(eintraege: list[tuple[str, str, str, str]]) -> None:
    """Kennzahlenreihe: (Label, Wert, Unterzeile, Ton 'gut'/'schlecht'/'')."""
    teile = [
        f'<div class="kpi"><div class="kpi-label">{html.escape(l)}</div><div class="kpi-wert">{html.escape(w)}</div>'
        f'<div class="kpi-sub {t}">{html.escape(s)}</div></div>'
        for l, w, s, t in eintraege
    ]
    st.markdown('<div class="kpis">' + "".join(teile) + "</div>", unsafe_allow_html=True)


def veraenderung(jetzt: float, vorher: float | None, mehr_ist_gut: bool = True) -> tuple[str, str]:
    if not vorher:
        return "", ""
    diff = jetzt - vorher
    ton = "gut" if (diff > 0) == mehr_ist_gut else "schlecht"
    return f"{'▲' if diff > 0 else '▼'} {prozent(abs(diff / vorher))} gegenüber Vorjahr", ton


def anteile(df: pd.DataFrame, name: str, wert: str, farbe: str | None = None, farbspalte: str | None = None,
            unter: str | None = None, n: int | None = None, gesamt: float | None = None) -> None:
    """Liste mit Anteilsbalken (Name, Betrag, Anteil), wie in Analytics-Dashboards."""
    df = df[df[wert] > 0].sort_values(wert, ascending=False)
    if df.empty:
        st.caption("Keine Beträge.")
        return
    summe = gesamt or df[wert].sum()
    if n and len(df) > n:
        rest = df.iloc[n:]
        df = pd.concat([df.iloc[:n], pd.DataFrame([{name: f"Weitere ({len(rest)})", wert: rest[wert].sum()}])])
    hoechst = df[wert].max()
    zeilen = []
    for _, r in df.iterrows():
        f = r[farbspalte] if farbspalte and isinstance(r.get(farbspalte), str) else (farbe or ERTRAG)
        sub = f"<small>{html.escape(str(r[unter]))}</small>" if unter and isinstance(r.get(unter), str) and r[unter] else ""
        zeilen.append(
            f'<div class="liste-zeile"><div class="liste-name">{html.escape(str(r[name]))}{sub}</div>'
            f'<div class="liste-wert">{mio(r[wert])}</div><div class="liste-anteil">{prozent(r[wert] / summe)}</div>'
            f'<div class="liste-bar"><div style="width:{max(r[wert] / hoechst * 100, 0.8):.1f}%;background:{f}"></div></div></div>'
        )
    st.markdown('<div class="liste">' + "".join(zeilen) + "</div>", unsafe_allow_html=True)


def stapel(df: pd.DataFrame, wert: str, farbspalte: str, name: str) -> None:
    """Ein 100-%-Balken mit Lücken zwischen den Segmenten."""
    summe = df[wert].clip(lower=0).sum()
    teile = "".join(
        f'<div title="{html.escape(str(r[name]))}: {prozent(r[wert] / summe)}" '
        f'style="width:{r[wert] / summe * 100:.2f}%;background:{r[farbspalte]}"></div>'
        for _, r in df.iterrows() if r[wert] > 0
    )
    st.markdown(f'<div class="stapel">{teile}</div>', unsafe_allow_html=True)


def zeige(chart, hoehe: int = 280) -> None:
    chart = (
        chart.properties(height=hoehe)
        .configure_view(stroke=None)
        .configure_axis(gridColor="#eef0f2", domainColor="#d0d5dd", labelColor=TEXT2, titleColor=TEXT2,
                        labelFontSize=11, titleFontSize=11, titleFontWeight="normal", tickColor="#d0d5dd")
        .configure_legend(labelColor="#344054", titleColor=TEXT2, orient="top", labelFontSize=11, titleFontSize=11)
    )
    st.altair_chart(chart, width="stretch")


def hinweis(text: str) -> None:
    st.markdown(f'<div class="hinweis">{text}</div>', unsafe_allow_html=True)


def feld(label: str, text) -> None:
    if isinstance(text, str) and text:
        st.markdown(f'<div class="feld-label">{label}</div><div class="feld-text">{html.escape(text)}</div>',
                    unsafe_allow_html=True)


def erlaeuterung_md(text: str) -> str:
    """Erläuterungstext der Stadt als Markdown: Zeilen mit ' | ' werden zu Tabellen, Absätze werden zusammengeführt."""
    bloecke: list[tuple[str, list[str]]] = []
    for zeile in text.splitlines():
        art = "tabelle" if " | " in zeile else "text"
        if bloecke and bloecke[-1][0] == art:
            bloecke[-1][1].append(zeile)
        else:
            bloecke.append((art, [zeile]))
    teile = []
    for art, zeilen in bloecke:
        if art == "text":
            absatz, absaetze = [], []
            for z in zeilen:
                absatz.append(z)
                if z.rstrip().endswith((".", ":")):
                    absaetze.append(" ".join(absatz))
                    absatz = []
            if absatz:
                absaetze.append(" ".join(absatz))
            teile.append("\n\n".join(a.replace("*", "\\*").replace("$", "\\$") for a in absaetze))
        else:
            zellen = [[c.replace("|", "/").replace("$", "\\$") for c in z.split(" | ")] for z in zeilen]
            breite = max(len(z) for z in zellen)
            # Kopfzeilen haben links keine Bezeichnung: rechtsbündig auffüllen, Datenzeilen links
            zellen = [([""] * (breite - len(z)) + z) if i == 0 else (z + [""] * (breite - len(z))) for i, z in enumerate(zellen)]
            md = ["| " + " | ".join(zellen[0]) + " |", "|" + "---|" * breite]
            md += ["| " + " | ".join(z) + " |" for z in zellen[1:]]
            teile.append("\n".join(md))
    return "\n\n".join(teile)


# ---------------------------------------------------------------------------- Herkunft der Erträge

HERKUNFT = {
    "Eigene Steuern der Stadt": "Gewerbe-, Grund-, Vergnügung-, Hunde- und Zweitwohnungsteuer, Kulturförderabgabe",
    "Anteil an Einkommen- und Umsatzsteuer": "Gemeindeanteile an Bundes-/Landessteuern, Familienleistungsausgleich",
    "Schlüsselzuweisungen des Landes": "allgemeine Zuweisung des Landes NRW nach dem Gemeindefinanzierungsgesetz",
    "Weitere Zuweisungen und Zuschüsse": "zweckgebunden von Land, Bund, EU und Dritten, z. B. Offener Ganztag",
    "Gebühren und Entgelte": "Verwaltungs- und Benutzungsgebühren, Elternbeiträge, Mieten, Eintritte",
    "Kostenerstattungen": "Erstattungen anderer öffentlicher Stellen und Dritter für Leistungen der Stadt",
    "Finanzerträge": "Zinsen, Gewinnausschüttungen und Dividenden städtischer Beteiligungen",
    "Sonstige Erträge": "Transfererträge, Auflösung von Sonderposten, außerordentliche Erträge u. a.",
}
HERKUNFT_FARBE = dict(zip(HERKUNFT, KATEGORIEN, strict=True))
STEUERARTEN = [  # (Stichwort in der Bezeichnung, Anzeigename)
    ("Gewerbesteuer", "Gewerbesteuer"), ("Einkommensteuer", "Gemeindeanteil Einkommensteuer"),
    ("Umsatzsteuer", "Gemeindeanteil Umsatzsteuer"), ("Grundsteuer B", "Grundsteuer B"), ("Grundsteuer A", "Grundsteuer A"),
    ("Familienleistungsausgleich", "Familienleistungsausgleich"), ("Kulturförderabgabe", "Kulturförderabgabe"),
    ("sexuelle", "Steuer auf sexuelle Vergnügungen"), ("Vergnügungssteuer", "Vergnügungssteuer"),
    ("Hundesteuer", "Hundesteuer"), ("Zweitwohnungssteuer", "Zweitwohnungssteuer"),
]
AUFWANDSARTEN = {
    "Personalaufwendungen": "Gehälter und Sozialabgaben der städtischen Beschäftigten",
    "Versorgungsaufwendungen": "Pensionen und Beihilfen",
    "Aufwendungen für Sach- und Dienstleistungen": "Unterhaltung, Bewirtschaftung, Dienstleistungen Dritter",
    "Bilanzielle Abschreibungen": "Wertverlust von Gebäuden, Straßen und Ausstattung",
    "Transferaufwendungen": "Sozialleistungen, Zuschüsse an Träger und Vereine, Umlagen an den LVR",
    "sonstige ordentl. Aufwendungen": "u. a. Mieten an die Gebäudewirtschaft, Erstattungen, Geschäftsaufwand",
    "Zinsen und sonst. Finanzaufwendungen": "Zinsen für Kredite",
}


@st.cache_data
def posten() -> pd.DataFrame:
    p = lade("posten")
    p["steuerart"] = p["posten"].map(lambda t: next((n for s, n in STEUERARTEN if s in t), None))
    return p


def posten_fuer(teilplan: str, zeile_nr: int, jahr: int, stand: str, plan: str = "Teilergebnisplan"):
    """Einzelposten einer Erläuterung für ein Jahr: aus derselben Fassung, sonst aus der neuesten mit diesem Jahr."""
    p = posten()
    p = p[(p["teilplan_nr"] == teilplan) & (p["zeile_nr"] == zeile_nr) & (p["jahr"] == jahr) & (p["plan"] == plan)]
    if p.empty:
        return p, None
    quelle = stand if stand in set(p["stand"]) else p["stand"].max()
    return p[p["stand"] == quelle], quelle


@st.cache_data
def herkunft(jahr: int, stand: str, typ: str) -> tuple[pd.DataFrame, str | None]:
    """Erträge eines Jahres nach Herkunft; Steuern und Zuwendungen über die Einzelposten aus Produktgruppe 1601 geteilt."""
    d = ergebnisplan[(ergebnisplan["stand"] == stand) & (ergebnisplan["jahr"] == jahr) & (ergebnisplan["typ"] == typ)
                     & (ergebnisplan["art"] == "Ertrag")]
    z = d.groupby("zeile_nr")["betrag_eur"].sum()
    werte: dict[str, float] = dict.fromkeys(HERKUNFT, 0.0)
    steuern = z.get(1, 0.0)
    teil, quelle = posten_fuer("1601", 1, jahr, stand)
    teil = teil[teil["steuerart"].notna()] if not teil.empty else teil
    if not teil.empty and teil["betrag_eur"].sum() > 0:
        eigen = teil.loc[teil["quelle"] == "Eigene Steuern", "betrag_eur"].sum() / teil["betrag_eur"].sum()
        werte["Eigene Steuern der Stadt"] = steuern * eigen
        werte["Anteil an Einkommen- und Umsatzsteuer"] = steuern * (1 - eigen)
    else:
        werte["Eigene Steuern der Stadt"] = steuern  # vor 2019 keine Aufteilung verfügbar
        quelle = None
    zuw = z.get(2, 0.0)
    sz, _ = posten_fuer("1601", 2, jahr, stand)
    schluessel = sz.loc[sz["posten"].str.contains("Schlüsselzuweisung"), "betrag_eur"].sum() if not sz.empty else 0.0
    werte["Schlüsselzuweisungen des Landes"] = min(schluessel, zuw)
    werte["Weitere Zuweisungen und Zuschüsse"] = zuw - werte["Schlüsselzuweisungen des Landes"]
    werte["Gebühren und Entgelte"] = z.get(4, 0.0) + z.get(5, 0.0)
    werte["Kostenerstattungen"] = z.get(6, 0.0)
    werte["Finanzerträge"] = z.get(19, 0.0)
    werte["Sonstige Erträge"] = z.sum() - sum(werte.values())
    df = pd.DataFrame({"herkunft": list(werte), "betrag_eur": list(werte.values())})
    df["beschreibung"] = df["herkunft"].map(HERKUNFT)
    df["farbe"] = df["herkunft"].map(HERKUNFT_FARBE)
    return df, quelle


# ---------------------------------------------------------------------------- Seitenleiste

with st.sidebar:
    st.markdown("### Haushalt Köln")
    st.caption("Offene Daten aus allen Haushaltsplänen 2016/2017 bis 2027/2028")
    jahr = st.selectbox("Jahr", jahre, index=jahre.index(2026) if 2026 in jahre else len(jahre) - 1, key="jahr")
    auswahl = beste[beste["jahr"] == jahr].iloc[0]
    stand, typ = auswahl["stand"], auswahl["typ"]
    st.markdown(pill(typ, stand), unsafe_allow_html=True)
    st.caption(
        "**Ist** = Rechnungsergebnis, **Plan** = Ansatz bzw. Mittelfristplanung. Ein Ist gibt es für 2014, 2016, 2017, "
        "2018, 2020, 2021 (vorläufig), 2023 und 2025; sonst steht der Plan aus der neuesten Fassung."
    )


def jahr_daten(df: pd.DataFrame) -> pd.DataFrame:
    return df[(df["stand"] == stand) & (df["jahr"] == jahr) & (df["typ"] == typ)]


def vorjahr(spalte: str) -> float | None:
    v = beste[beste["jahr"] == jahr - 1]
    return float(v[spalte].iloc[0]) if len(v) else None


def fassung_fuer(df: pd.DataFrame) -> str | None:
    """Die ausgewählte Fassung, wenn die Tabelle sie enthält, sonst die neueste."""
    if df.empty:
        return None
    return stand if stand in set(df["stand"]) else df["stand"].max()


# ---------------------------------------------------------------------------- Seiten


def seite_ueberblick() -> None:
    kopf("Haushalt Köln", f"Woher hat die Stadt ihr Geld, wofür gibt sie es aus? {pill(typ, stand)}")
    inv = lade("investitionen")
    inv_j = inv[(inv["jahr"] == jahr) & (inv["art"] == "Ansatz") & (inv["richtung"] == "Auszahlung")]
    inv_j = inv_j[inv_j["stand"] == fassung_fuer(inv_j)]
    e, a, r, s = (float(auswahl[c]) for c in ("ertraege_eur", "aufwendungen_eur", "ergebnis_eur", "steuern_eur"))
    kpis([
        (f"Erträge {jahr}", mio(e, 0), *veraenderung(e, vorjahr("ertraege_eur"))),
        (f"Aufwendungen {jahr}", mio(a, 0), *veraenderung(a, vorjahr("aufwendungen_eur"), mehr_ist_gut=False)),
        (f"Jahresergebnis {jahr}", mio(r, 0), "Überschuss" if r >= 0 else "Defizit", "gut" if r >= 0 else "schlecht"),
        (f"Steuern {jahr}", mio(s, 0), f"{prozent(s / e)} der Erträge", ""),
        (f"Investitionen {jahr}", mio(inv_j["betrag_eur"].sum(), 0), "Auszahlungen für Maßnahmen", ""),
    ])

    with karte("Entwicklung 2014 bis 2031", "Je Jahr das Ist, sonst der Plan aus der neuesten Fassung (blass); "
                                            "das gewählte Jahr ist umrandet"):
        mass = st.segmented_control("Kennzahl", ["Erträge & Aufwendungen", "Jahresergebnis", "Steuern"],
                                    default="Erträge & Aufwendungen", label_visibility="collapsed")
        b = beste.assign(gewaehlt=beste["jahr"] == jahr)
        tt = [alt.Tooltip("jahr:O", title="Jahr"), alt.Tooltip("typ:N", title="Typ"), alt.Tooltip("stand:N", title="Fassung")]
        rand = dict(strokeWidth=alt.condition("datum.gewaehlt", alt.value(2), alt.value(0)), stroke=alt.value("#111"))
        deckkraft = alt.Opacity("typ:N", sort=TYPEN, scale=TYP_DECKKRAFT, title=None)
        if mass == "Jahresergebnis":
            c = alt.Chart(b.assign(text=b["ergebnis_eur"].map(mio))).mark_bar(cornerRadiusEnd=3).encode(
                x=JAHR_ACHSE, y=alt.Y("ergebnis_eur:Q", title="Mio. €", axis=MIO_ACHSE),
                color=alt.condition("datum.ergebnis_eur >= 0", alt.value(ERTRAG), alt.value(AUFWAND)),
                opacity=deckkraft, tooltip=tt + [alt.Tooltip("text:N", title="Jahresergebnis")], **rand)
        elif mass == "Steuern":
            c = alt.Chart(b.assign(text=b["steuern_eur"].map(mio))).mark_bar(cornerRadiusEnd=3, color=ERTRAG).encode(
                x=JAHR_ACHSE, y=alt.Y("steuern_eur:Q", title="Mio. €", axis=MIO_ACHSE),
                opacity=deckkraft, tooltip=tt + [alt.Tooltip("text:N", title="Steuern")], **rand)
        else:
            lang = b.melt(id_vars=["jahr", "typ", "stand", "gewaehlt"], value_vars=["ertraege_eur", "aufwendungen_eur"],
                          var_name="art", value_name="eur")
            lang["art"] = lang["art"].map({"ertraege_eur": "Erträge", "aufwendungen_eur": "Aufwendungen"})
            lang["text"] = lang["eur"].map(mio)
            c = alt.Chart(lang).mark_bar(cornerRadiusEnd=3).encode(
                x=JAHR_ACHSE, xOffset=alt.XOffset("art:N", sort=["Erträge", "Aufwendungen"]),
                y=alt.Y("eur:Q", title="Mio. €", axis=MIO_ACHSE),
                color=alt.Color("art:N", title=None, sort=["Erträge", "Aufwendungen"],
                                scale=alt.Scale(domain=["Erträge", "Aufwendungen"], range=[ERTRAG, AUFWAND])),
                opacity=deckkraft, tooltip=tt + ["art:N", alt.Tooltip("text:N", title="Betrag")], **rand)
        zeige(c, 300)

    links, rechts = st.columns(2, gap="medium")
    with links, karte(f"Woher das Geld kommt · {jahr}", "Erträge nach Herkunft"):
        hk, _ = herkunft(jahr, stand, typ)
        stapel(hk, "betrag_eur", "farbe", "herkunft")
        anteile(hk, "herkunft", "betrag_eur", farbspalte="farbe", unter="beschreibung")
        st.page_link(SEITE_EINNAHMEN, label="Alle Einnahmen im Detail", icon=":material/arrow_forward:")
    with rechts, karte(f"Wohin das Geld geht · {jahr}", "Aufwendungen nach Produktbereich"):
        pb = netto(jahr_daten(ergebnisplan), ["produktbereich_nr", "produktbereich"])
        pb["bereich"] = pb["produktbereich_nr"] + " " + pb["produktbereich"]
        anteile(pb, "bereich", "aufwand", farbe=AUFWAND, n=10)
        st.page_link(SEITE_AUSGABEN, label="Alle Ausgaben im Detail", icon=":material/arrow_forward:")
        st.page_link(SEITE_PG, label="Steckbrief einer Produktgruppe", icon=":material/arrow_forward:")


def seite_einnahmen() -> None:
    kopf("Woher das Geld kommt", f"Alle Erträge der Stadt nach Herkunft, Art und Einzelposten {pill(typ, stand)}")
    hk, quelle = herkunft(jahr, stand, typ)
    gesamt = hk["betrag_eur"].sum()
    g = hk.set_index("herkunft")["betrag_eur"]
    steuern = g["Eigene Steuern der Stadt"] + g["Anteil an Einkommen- und Umsatzsteuer"]
    land = g["Schlüsselzuweisungen des Landes"] + g["Weitere Zuweisungen und Zuschüsse"]
    kpis([
        (f"Erträge {jahr}", mio(gesamt, 0), *veraenderung(gesamt, vorjahr("ertraege_eur"))),
        ("Steuern", mio(steuern, 0), f"{prozent(steuern / gesamt)} der Erträge", ""),
        ("Zuweisungen & Zuschüsse", mio(land, 0), f"{prozent(land / gesamt)} · vor allem Land NRW", ""),
        ("Gebühren & Entgelte", mio(g["Gebühren und Entgelte"], 0), f"{prozent(g['Gebühren und Entgelte'] / gesamt)} der Erträge", ""),
        ("Kostenerstattungen", mio(g["Kostenerstattungen"], 0), f"{prozent(g['Kostenerstattungen'] / gesamt)} der Erträge", ""),
    ])
    links, rechts = st.columns([5, 6], gap="medium")
    with links, karte(f"Herkunft · {jahr}", "Erträge nach Geldgeber und Art"):
        stapel(hk, "betrag_eur", "farbe", "herkunft")
        anteile(hk, "herkunft", "betrag_eur", farbspalte="farbe", unter="beschreibung")
        if quelle and quelle != stand:
            hinweis(f"Aufteilung der Steuern und Schlüsselzuweisungen nach dem Plan im Haushalt {kurz(quelle)}; "
                    f"die Summe ist das {typ} {jahr}.")
        elif not quelle:
            hinweis("Vor 2019 lassen sich die Steuern nicht nach Art aufteilen.")
    with rechts, karte("Herkunft im Zeitverlauf", "Je Jahr die belastbarste Fassung"):
        reihen = []
        for _, b in beste.iterrows():
            h, _ = herkunft(int(b["jahr"]), b["stand"], b["typ"])
            reihen.append(h.assign(jahr=int(b["jahr"]), typ=b["typ"]))
        verlauf = pd.concat(reihen)
        verlauf["text"] = verlauf["betrag_eur"].map(mio)
        verlauf["ordnung"] = verlauf["herkunft"].map({h: i for i, h in enumerate(HERKUNFT)})
        c = alt.Chart(verlauf).mark_bar(stroke="#fff", strokeWidth=1).encode(
            x=JAHR_ACHSE, y=alt.Y("sum(betrag_eur):Q", title="Mio. €", axis=MIO_ACHSE),
            color=alt.Color("herkunft:N", title=None, sort=list(HERKUNFT), scale=alt.Scale(domain=list(HERKUNFT), range=KATEGORIEN),
                            legend=alt.Legend(columns=2, labelLimit=260)),
            order=alt.Order("ordnung:Q"), opacity=alt.Opacity("typ:N", sort=TYPEN, scale=TYP_DECKKRAFT, legend=None),
            tooltip=["jahr:O", "herkunft:N", alt.Tooltip("text:N", title="Betrag"), "typ:N"])
        zeige(c, 430)

    p = posten()
    links, rechts = st.columns(2, gap="medium")
    teil, q = posten_fuer("1601", 1, jahr, stand)
    teil = teil[teil["steuerart"].notna()] if not teil.empty else teil
    with links, karte("Steuern im Detail", f"Plan laut Haushalt {kurz(q)}, Produktgruppe 1601" if q else "ab 2019"):
        if teil.empty:
            st.caption("Für dieses Jahr gibt es keine Aufteilung der Steuern in den Haushaltsplänen.")
        else:
            s = teil.groupby("steuerart", as_index=False)["betrag_eur"].sum()
            s["art"] = s["steuerart"].map(lambda x: "Anteil an Bundes-/Landessteuer" if any(
                w in x for w in ("Einkommen", "Umsatz", "Familien")) else "eigene Steuer der Stadt")
            anteile(s, "steuerart", "betrag_eur", farbe=ERTRAG, unter="art")
    with rechts, karte("Die großen Steuern über die Jahre", "Plan aus der neuesten Fassung je Jahr"):
        s = p[p["steuerart"].notna() & (p["teilplan_nr"] == "1601") & (p["zeile_nr"] == 1)]
        neueste = s.groupby("jahr")["stand"].transform("max")
        s = s[s["stand"] == neueste].groupby(["jahr", "steuerart", "stand"], as_index=False)["betrag_eur"].sum()
        gross = ["Gewerbesteuer", "Gemeindeanteil Einkommensteuer", "Gemeindeanteil Umsatzsteuer", "Grundsteuer B"]
        s = s[s["steuerart"].isin(gross)].assign(text=lambda d: d["betrag_eur"].map(mio))
        c = alt.Chart(s).mark_line(point=alt.OverlayMarkDef(size=40), strokeWidth=2).encode(
            x=JAHR_ACHSE, y=alt.Y("betrag_eur:Q", title="Mio. €", axis=MIO_ACHSE),
            color=alt.Color("steuerart:N", title=None, sort=gross, scale=alt.Scale(domain=gross, range=KATEGORIEN[:4]),
                            legend=alt.Legend(columns=2, labelLimit=260)),
            tooltip=["jahr:O", "steuerart:N", alt.Tooltip("text:N", title="Plan"), alt.Tooltip("stand:N", title="Fassung")])
        zeige(c, 330)

    with karte("Land, Bund und weitere Geldgeber", "Einzelposten der Zuweisungen und Zuschüsse aus den Erläuterungen"):
        z = p[(p["zeile_nr"] == 2) & (p["plan"] == "Teilergebnisplan") & (p["jahr"] == jahr)]
        z = z[z["stand"] == fassung_fuer(z)]
        if z.empty:
            st.caption("Für dieses Jahr gibt es keine Einzelposten (erst ab dem Haushalt 2019).")
        else:
            z = z.assign(gruppe=z["teilplan_nr"] + " " + z["teilplan_nr"].map(TP_NAME).fillna(""))
            z["unter"] = z["quelle"] + " · " + z["gruppe"]
            z["farbe"] = z["quelle"].map({"Land NRW": KATEGORIEN[0], "Bund": KATEGORIEN[1], "EU": KATEGORIEN[2]}).fillna(KATEGORIEN[7])
            anteile(z, "posten", "betrag_eur", farbspalte="farbe", unter="unter", n=15)
            hinweis(f"Stand: Haushalt {kurz(z['stand'].iloc[0])}. Nur Posten, die die Stadt in ihren Erläuterungen als "
                    f"Tabelle aufführt: zusammen {mio(z['betrag_eur'].sum())} von {mio(land)} Zuweisungen und Zuschüssen. "
                    "Herkunft nach der Bezeichnung zugeordnet.")

    detail_art("Ertrag")


def detail_art(art: str) -> None:
    """Eine Ertrags- oder Aufwandsart: welche Produktgruppen sie tragen, Einzelposten und Erläuterungen der Stadt."""
    d = jahr_daten(ergebnisplan)
    d = d[d["art"] == art]
    arten = d.groupby(["zeile_nr", "zeile"], as_index=False)["betrag_eur"].sum().sort_values("betrag_eur", ascending=False)
    titel = "Eine Ertragsart im Detail" if art == "Ertrag" else "Eine Aufwandsart im Detail"
    with karte(titel, "Welche Produktgruppen sie betrifft und was die Stadt dazu erläutert"):
        optionen = [f"{r.zeile} · {mio(r.betrag_eur, 0)}" for r in arten.itertuples()]
        vorgabe = 4 if art == "Ertrag" else 13
        start = next((i for i, r in enumerate(arten.itertuples()) if r.zeile_nr == vorgabe), 0)
        wahl = st.selectbox("Art", optionen, index=start, key=f"art_{art}")
        zeile_nr = int(arten.iloc[optionen.index(wahl)]["zeile_nr"])
        gruppen = d[d["zeile_nr"] == zeile_nr].groupby(["teilplan_nr", "teilplan"], as_index=False)["betrag_eur"].sum()
        gruppen["name"] = gruppen["teilplan_nr"] + " " + gruppen["teilplan"]
        gruppen = gruppen.sort_values("betrag_eur", ascending=False)
        links, rechts = st.columns([5, 6], gap="large")
        with links:
            st.markdown('<div class="feld-label">Nach Produktgruppe</div>', unsafe_allow_html=True)
            anteile(gruppen, "name", "betrag_eur", farbe=ERTRAG if art == "Ertrag" else AUFWAND, n=12)
        with rechts:
            g_wahl = st.selectbox("Erläuterung der Produktgruppe", gruppen["name"].tolist(), key=f"g_{art}_{zeile_nr}")
            tp = g_wahl.split(" ", 1)[0]
            erl = lade("erlaeuterungen")
            e = erl[(erl["teilplan_nr"] == tp) & (erl["zeile_nr"] == zeile_nr) & (erl["plan"] == "Teilergebnisplan")]
            if e.empty:
                st.caption("Zu dieser Zeile gibt es in den Haushaltsplänen keine Erläuterung.")
            else:
                e_stand = fassung_fuer(e)
                hinweis(f"Erläuterung aus dem Haushalt {kurz(e_stand)}")
                for _, r in e[e["stand"] == e_stand].iterrows():
                    st.markdown(erlaeuterung_md(r["text"]))


def seite_ausgaben() -> None:
    kopf("Wohin das Geld geht", f"Alle Aufwendungen der Stadt nach Art, Bereich und Einzelposten {pill(typ, stand)}")
    d = jahr_daten(ergebnisplan)
    arten = d[d["art"] == "Aufwand"].groupby("zeile", as_index=False)["betrag_eur"].sum()
    arten = arten[arten["betrag_eur"] > 0].sort_values("betrag_eur", ascending=False).reset_index(drop=True)
    gesamt = arten["betrag_eur"].sum()
    a = arten.set_index("zeile")["betrag_eur"]

    def anteil_kpi(label: str, zeile: str, text: str) -> tuple[str, str, str, str]:
        return (label, mio(a.get(zeile, 0), 0), f"{prozent(a.get(zeile, 0) / gesamt)} · {text}", "")

    kpis([
        (f"Aufwendungen {jahr}", mio(gesamt, 0), *veraenderung(gesamt, vorjahr("aufwendungen_eur"), mehr_ist_gut=False)),
        anteil_kpi("Transfers", "Transferaufwendungen", "Sozialleistungen, Umlagen"),
        anteil_kpi("Personal", "Personalaufwendungen", "der Aufwendungen"),
        anteil_kpi("Sonstiges inkl. Mieten", "sonstige ordentl. Aufwendungen", "der Aufwendungen"),
        anteil_kpi("Sach- und Dienstleistungen", "Aufwendungen für Sach- und Dienstleistungen", "der Aufwendungen"),
    ])
    arten["beschreibung"] = arten["zeile"].map(AUFWANDSARTEN).fillna("")
    arten["farbe"] = [KATEGORIEN[i] if i < 7 else KATEGORIEN[7] for i in range(len(arten))]
    links, rechts = st.columns(2, gap="medium")
    with links, karte(f"Nach Art · {jahr}", "Wofür das Geld ausgegeben wird"):
        stapel(arten, "betrag_eur", "farbe", "zeile")
        anteile(arten, "zeile", "betrag_eur", farbspalte="farbe", unter="beschreibung")
    with rechts, karte(f"Nach Produktbereich · {jahr}", "Aufwand oder Zuschussbedarf (Aufwand − Ertrag)"):
        mass = st.segmented_control("Maß", ["Aufwand", "Zuschussbedarf"], default="Aufwand", key="mass_pb",
                                    label_visibility="collapsed")
        pb = netto(d, ["produktbereich_nr", "produktbereich"])
        pb["bereich"] = pb["produktbereich_nr"] + " " + pb["produktbereich"]
        zuschuss = mass == "Zuschussbedarf"
        anteile(pb, "bereich", "zuschuss" if zuschuss else "aufwand", farbe=LILA if zuschuss else AUFWAND, n=12)
        if zuschuss:
            hinweis("Zuschussbedarf: was ein Bereich netto aus allgemeinen Mitteln braucht. Die Allgemeine "
                    "Finanzwirtschaft (16) mit den Steuern ist der große Überschussbereich.")

    with karte("Aufwendungen nach Art im Zeitverlauf", "Je Jahr die belastbarste Fassung"):
        bz = beste_zeilen("ergebnisplan")
        reihenfolge = arten["zeile"].tolist()[:7]
        v = bz[(bz["art"] == "Aufwand") & bz["zeile"].isin(reihenfolge)].groupby(["jahr", "typ", "zeile"], as_index=False)[
            "betrag_eur"].sum()
        v["text"] = v["betrag_eur"].map(mio)
        v["ordnung"] = v["zeile"].map({z: i for i, z in enumerate(reihenfolge)})
        c = alt.Chart(v).mark_bar(stroke="#fff", strokeWidth=1).encode(
            x=JAHR_ACHSE, y=alt.Y("sum(betrag_eur):Q", title="Mio. €", axis=MIO_ACHSE),
            color=alt.Color("zeile:N", title=None, sort=reihenfolge, scale=alt.Scale(domain=reihenfolge, range=KATEGORIEN[:7]),
                            legend=alt.Legend(columns=3, labelLimit=260)),
            order=alt.Order("ordnung:Q"), opacity=alt.Opacity("typ:N", sort=TYPEN, scale=TYP_DECKKRAFT, legend=None),
            tooltip=["jahr:O", "zeile:N", alt.Tooltip("text:N", title="Betrag"), "typ:N"])
        zeige(c, 380)

    p = posten()
    with karte("Größte Einzelposten", "Aus den Tabellen der Erläuterungen, z. B. Umlagen an den Landschaftsverband"):
        z = p[(p["plan"] == "Teilergebnisplan") & (p["jahr"] == jahr) & p["zeile_nr"].isin([11, 12, 13, 14, 15, 16, 20])]
        z = z[z["stand"] == fassung_fuer(z)]
        if z.empty:
            st.caption("Für dieses Jahr gibt es keine Einzelposten (erst ab dem Haushalt 2019).")
        else:
            z = z.assign(unter=z["teilplan_nr"] + " " + z["teilplan_nr"].map(TP_NAME).fillna(""))
            anteile(z, "posten", "betrag_eur", farbe=AUFWAND, unter="unter", n=15, gesamt=gesamt)
            hinweis(f"Anteil an allen Aufwendungen {jahr}. Stand: Haushalt {kurz(z['stand'].iloc[0])}.")
    detail_art("Aufwand")


def kennzahl_reihe(k: pd.DataFrame) -> pd.DataFrame:
    """Je Jahr der belastbarste Wert einer Kennzahl über alle Band-3-Fassungen."""
    k = k.assign(rang=rang(k["typ"])).sort_values(["jahr", "rang", "stand"])
    return k.groupby("jahr", as_index=False).last()


def seite_produktgruppe() -> None:
    d_jahr = jahr_daten(ergebnisplan)
    gruppen = d_jahr.drop_duplicates("teilplan_nr").sort_values("teilplan_nr")
    optionen = (gruppen["teilplan_nr"] + " " + gruppen["teilplan"]).tolist()
    vorgabe = next((i for i, o in enumerate(optionen) if o.startswith("0301")), 0)
    wahl = st.selectbox("Produktgruppe", optionen, index=vorgabe, key="pg")
    tp = wahl.split(" ", 1)[0]
    zeile = gruppen[gruppen["teilplan_nr"] == tp].iloc[0]
    kopf(f"{tp} {zeile['teilplan']}",
         f"Produktbereich {zeile['produktbereich_nr']} {html.escape(zeile['produktbereich'])} {pill(typ, stand)}")

    sb = lade("steckbriefe")
    s_alle = sb[sb["teilplan_nr"] == tp]
    s_stand = s_alle["stand"].max() if len(s_alle) else None
    s_gruppe = s_alle[(s_alle["stand"] == s_stand) & (s_alle["produkt_nr"] == "")]

    d = d_jahr[d_jahr["teilplan_nr"] == tp]
    n = netto(d, ["teilplan_nr"])
    aufwand, ertrag, zuschuss = (float(n[c].sum()) for c in ("aufwand", "ertrag", "zuschuss"))
    inv = lade("investitionen")
    inv_tp = inv[(inv["teilplan_nr"] == tp) & (inv["art"] == "Ansatz")]
    inv_stand = fassung_fuer(inv_tp)
    inv_j = inv_tp[(inv_tp["stand"] == inv_stand) & (inv_tp["jahr"] == jahr) & (inv_tp["richtung"] == "Auszahlung")]
    kpis([
        (f"Aufwendungen {jahr}", mio(aufwand, 1), f"{prozent(aufwand / float(auswahl['aufwendungen_eur']))} der Stadt", ""),
        (f"Erträge {jahr}", mio(ertrag, 1), f"deckt {prozent(ertrag / aufwand) if aufwand else '–'} der Aufwendungen", ""),
        ("Zuschussbedarf", mio(zuschuss, 1), "Aufwand − Ertrag inkl. interner Leistungen", "schlecht" if zuschuss > 0 else "gut"),
        (f"Investitionen {jahr}", mio(inv_j["betrag_eur"].sum(), 1), f"{inv_j['massnahme_nr'].nunique()} Maßnahmen", ""),
    ])

    links, rechts = st.columns([6, 5], gap="medium")
    with links, karte("Aufgabe", f"Aus Band 3 des Haushalts {kurz(s_stand)}" if s_stand else ""):
        if s_gruppe.empty:
            st.caption("Für diese Produktgruppe gibt es in Band 3 keine Beschreibung.")
        else:
            r = s_gruppe.iloc[0]
            for f, label in [("aufgabe", "Aufgabe"), ("zielgruppe", "Zielgruppe"), ("rechtsgrundlage", "Rechtsgrundlage"),
                             ("ziele", "Ziele")]:
                feld(label, r[f])
    with rechts, karte("Erträge und Aufwendungen über die Jahre", "Je Jahr das Ist, sonst der Plan (blass)"):
        bz = beste_zeilen("ergebnisplan")
        z = netto(bz[bz["teilplan_nr"] == tp], ["jahr", "typ"])
        lang = z.melt(id_vars=["jahr", "typ"], value_vars=["aufwand", "ertrag"], var_name="art", value_name="eur")
        lang["art"] = lang["art"].map({"aufwand": "Aufwendungen", "ertrag": "Erträge"})
        lang["text"] = lang["eur"].map(mio)
        c = alt.Chart(lang).mark_bar(cornerRadiusEnd=2).encode(
            x=JAHR_ACHSE, xOffset=alt.XOffset("art:N", sort=["Erträge", "Aufwendungen"]),
            y=alt.Y("eur:Q", title="Mio. €", axis=MIO_ACHSE),
            color=alt.Color("art:N", title=None, sort=["Erträge", "Aufwendungen"],
                            scale=alt.Scale(domain=["Erträge", "Aufwendungen"], range=[ERTRAG, AUFWAND])),
            opacity=alt.Opacity("typ:N", sort=TYPEN, scale=TYP_DECKKRAFT, legend=None),
            tooltip=["jahr:O", "art:N", "typ:N", alt.Tooltip("text:N", title="Betrag")])
        zeige(c, 300)
        hinweis("Produktgruppen wurden über die Jahre teils neu zugeschnitten.")

    links, rechts = st.columns(2, gap="medium")
    with links, karte(f"Woher das Geld kommt · {jahr}", "Erträge nach Art"):
        e = d[d["art"] == "Ertrag"].groupby("zeile", as_index=False)["betrag_eur"].sum()
        anteile(e, "zeile", "betrag_eur", farbe=ERTRAG)
    with rechts, karte(f"Wohin das Geld geht · {jahr}", "Aufwendungen nach Art"):
        a = d[d["art"].isin(["Aufwand", "Intern"])].groupby("zeile", as_index=False)["betrag_eur"].sum()
        a["zeile"] = a["zeile"].str.replace("Interne Leistungsbeziehung (Aufwand / (-) Ertrag)",
                                            "Interne Leistungen anderer Ämter", regex=False)
        a["beschreibung"] = a["zeile"].map(AUFWANDSARTEN).fillna("")
        anteile(a, "zeile", "betrag_eur", farbe=AUFWAND, unter="beschreibung")

    produkte_karte(tp, s_alle, s_stand)
    invest_karte(inv_tp, inv_stand)
    erlaeuterungen_karte(tp)


def produkte_karte(tp: str, s_alle: pd.DataFrame, s_stand: str | None) -> None:
    if s_stand is None:
        return
    kz = lade("kennzahlen")
    kz_tp = kz[kz["teilplan_nr"] == tp]
    prod = s_alle[(s_alle["stand"] == s_stand) & (s_alle["produkt_nr"] != "")]
    with karte("Produkte und Kennzahlen", f"Leistungen der Produktgruppe laut Band 3 des Haushalts {kurz(s_stand)}"):
        if not prod.empty:
            k_stand = kz_tp[kz_tp["stand"] == s_stand]
            kosten = k_stand[k_stand["schluessel"] == "Kosten"]
            k_jahr = jahr if jahr in set(kosten["jahr"]) else (int(kosten["jahr"].max()) if len(kosten) else None)
            tabelle = []
            for r in prod.itertuples():
                kk = k_stand[(k_stand["produkt_nr"] == r.produkt_nr) & (k_stand["jahr"] == k_jahr)]
                erste = kk[kk["art"] == "Kennzahl"].head(2)
                tabelle.append({
                    "Produkt": f"{r.produkt_nr} {r.produkt}", "Amt": r.amt,
                    f"Kosten {k_jahr}": kk.loc[kk["schluessel"] == "Kosten", "wert"].sum() / 1e6,
                    f"Leistungen {k_jahr}": kk.loc[kk["schluessel"] == "Leistungen", "wert"].sum() / 1e6,
                    "Kennzahlen": " · ".join(f"{x.kennzahl}: {zahl(x.wert)}" for x in erste.itertuples()),
                })
            t = pd.DataFrame(tabelle)
            hoechst = float(t[f"Kosten {k_jahr}"].max() or 1)
            st.dataframe(t, hide_index=True, width="stretch", column_config={
                f"Kosten {k_jahr}": st.column_config.ProgressColumn(format="%.1f Mio. €", min_value=0, max_value=hoechst),
                f"Leistungen {k_jahr}": st.column_config.NumberColumn(format="%.1f Mio. €"),
                "Kennzahlen": st.column_config.TextColumn(width="large"),
            })
            hinweis(f"Kosten und Leistungen laut Kostenrechnung {k_jahr}, einschließlich interner Verrechnungen.")
        einheiten = [("", "Produktgruppe insgesamt")] + [(r.produkt_nr, f"{r.produkt_nr} {r.produkt}") for r in prod.itertuples()]
        wahl = st.selectbox("Details zu", [e[1] for e in einheiten], index=1 if len(einheiten) > 1 else 0, key=f"prod_{tp}")
        produkt_nr = next(e[0] for e in einheiten if e[1] == wahl)
        if produkt_nr:
            r = prod[prod["produkt_nr"] == produkt_nr].iloc[0]
            for f, label in [("beschreibung", "Beschreibung"), ("ziele", "Ziele"), ("amt", "Verantwortlich")]:
                feld(label, r[f])
        k = kz_tp[(kz_tp["produkt_nr"] == produkt_nr) & (kz_tp["art"] == "Kennzahl")]
        if k.empty:
            st.caption("Keine Kennzahlen.")
            return
        aktuell = k[k["stand"] == k["stand"].max()]
        namen = aktuell.drop_duplicates("schluessel")[["schluessel", "kennzahl"]]
        breit = aktuell.pivot_table(index="kennzahl", columns=["jahr", "typ"], values="wert", aggfunc="first")
        breit.columns = [f"{j} {t}" for j, t in breit.columns]
        breit = breit.reindex(namen["kennzahl"].drop_duplicates())
        breit.index.name = "Kennzahl"
        st.markdown(f'<div class="feld-label">Kennzahlen laut Haushalt {kurz(aktuell["stand"].iloc[0])}</div>',
                    unsafe_allow_html=True)
        st.dataframe(breit.map(lambda v: "" if pd.isna(v) else zahl(v)), width="stretch")
        st.markdown('<div class="feld-label">Verlauf über alle Haushaltspläne</div>', unsafe_allow_html=True)
        kz_wahl = st.selectbox("Kennzahl", namen["kennzahl"].tolist(), key=f"kz_{tp}_{produkt_nr}")
        schluessel = namen.loc[namen["kennzahl"] == kz_wahl, "schluessel"].iloc[0]
        reihe = kennzahl_reihe(k[k["schluessel"] == schluessel]).assign(text=lambda x: x["wert"].map(zahl))
        tt = ["jahr:O", "typ:N", alt.Tooltip("text:N", title="Wert"), alt.Tooltip("stand:N", title="Fassung")]
        linie = alt.Chart(reihe).mark_line(strokeWidth=2, color=ERTRAG).encode(
            x=JAHR_ACHSE, y=alt.Y("wert:Q", title=None, scale=alt.Scale(zero=False)))
        punkte = alt.Chart(reihe).mark_point(filled=True, size=80).encode(
            x="jahr:O", y="wert:Q", tooltip=tt,
            color=alt.Color("typ:N", title=None, sort=TYPEN, scale=alt.Scale(domain=TYPEN, range=["#111827", "#5f6b7a", ERTRAG])))
        zeige(linie + punkte, 240)
        hinweis("Je Jahr das Ist, sonst der Plan aus dem neuesten Band 3. Bezeichnungen wurden über die Jahre leicht "
                "geändert; verbunden sind nur gleich lautende Kennzahlen.")


def invest_karte(inv_tp: pd.DataFrame, inv_stand: str | None) -> None:
    with karte("Investitionen", f"Maßnahmen oberhalb der Wertgrenze laut Haushalt {kurz(inv_stand)}" if inv_stand else ""):
        if inv_stand is None:
            st.caption("Keine Investitionsmaßnahmen.")
            return
        i = inv_tp[inv_tp["stand"] == inv_stand]
        links, rechts = st.columns([6, 5], gap="large")
        with links:
            je_jahr = i.groupby(["jahr", "typ", "richtung"], as_index=False)["betrag_eur"].sum()
            je_jahr["text"] = je_jahr["betrag_eur"].map(mio)
            c = alt.Chart(je_jahr).mark_bar(cornerRadiusEnd=2).encode(
                x=JAHR_ACHSE, xOffset=alt.XOffset("richtung:N", sort=["Einzahlung", "Auszahlung"]),
                y=alt.Y("betrag_eur:Q", title="Mio. €", axis=MIO_ACHSE),
                color=alt.Color("richtung:N", title=None, sort=["Einzahlung", "Auszahlung"],
                                scale=alt.Scale(domain=["Einzahlung", "Auszahlung"], range=[ERTRAG, AUFWAND])),
                opacity=alt.Opacity("typ:N", sort=TYPEN, scale=TYP_DECKKRAFT, title=None),
                tooltip=["jahr:O", "richtung:N", "typ:N", alt.Tooltip("text:N", title="Betrag")])
            zeige(c, 260)
            hinweis("Einzahlungen sind vor allem Fördermittel von Land und Bund.")
        with rechts:
            aus = i[i["richtung"] == "Auszahlung"]
            if aus.empty:
                st.caption("Keine Auszahlungen.")
                return
            m = aus.groupby(["massnahme_nr", "massnahme"], as_index=False).agg(
                betrag_eur=("betrag_eur", "sum"), bisher=("bisher_bereitgestellt_eur", "max"))
            m["unter"] = m["massnahme_nr"] + " · bisher bereitgestellt " + m["bisher"].map(mio)
            st.markdown(f'<div class="feld-label">Größte Maßnahmen, Auszahlungen {int(aus["jahr"].min())}–'
                        f'{int(aus["jahr"].max())}</div>', unsafe_allow_html=True)
            anteile(m, "massnahme", "betrag_eur", farbe=AUFWAND, unter="unter", n=10)


def erlaeuterungen_karte(tp: str) -> None:
    erl = lade("erlaeuterungen")
    e = erl[erl["teilplan_nr"] == tp]
    if e.empty:
        return
    e_stand = fassung_fuer(e)
    e = e[e["stand"] == e_stand]
    with karte("Erläuterungen der Stadt", f"Was hinter den Zahlen steht, aus Band 1 des Haushalts {kurz(e_stand)}"):
        for r in e.itertuples():
            titel = f"{r.plan} · Zeile {r.zeile_nr}: {r.titel}" if r.zeile_nr else f"{r.plan} · {r.titel}"
            with st.expander(titel):
                st.markdown(erlaeuterung_md(r.text))


def seite_aemter() -> None:
    kopf("Dezernate und Ämter", f"Dieselben Zahlen nach Organisation {pill(typ, stand)}")
    d = jahr_daten(lade("aemter"))
    mass = st.segmented_control("Maß", ["Aufwand", "Ertrag", "Zuschussbedarf"], default="Aufwand", key="mass_amt")
    spalte, farbe = {"Aufwand": ("aufwand", AUFWAND), "Ertrag": ("ertrag", ERTRAG),
                     "Zuschussbedarf": ("zuschuss", LILA)}[mass or "Aufwand"]
    amt = netto(d, ["dezernat", "amt_nr", "amt"])
    links, rechts = st.columns([5, 6], gap="medium")
    with links, karte(f"Dezernate · {jahr}"):
        dez = netto(d, ["dezernat"]).assign(name=lambda x: "Dezernat " + x["dezernat"])
        anteile(dez, "name", spalte, farbe=farbe)
    with rechts, karte(f"Ämter · {jahr}", "Die 20 größten"):
        amt["name"] = amt["amt_nr"] + " " + amt["amt"]
        amt["unter"] = "Dezernat " + amt["dezernat"]
        anteile(amt, "name", spalte, farbe=farbe, unter="unter", n=20)
    with karte("Alle Ämter"):
        t = amt.sort_values("aufwand", ascending=False)[["dezernat", "amt_nr", "amt", "aufwand", "ertrag", "zuschuss"]]
        t[["aufwand", "ertrag", "zuschuss"]] = t[["aufwand", "ertrag", "zuschuss"]] / 1e6
        st.dataframe(
            t.rename(columns={"dezernat": "Dezernat", "amt_nr": "Nr.", "amt": "Amt", "aufwand": "Aufwendungen",
                              "ertrag": "Erträge", "zuschuss": "Zuschussbedarf"}),
            hide_index=True, width="stretch",
            column_config={c: st.column_config.NumberColumn(format="%.1f Mio. €") for c in
                           ["Aufwendungen", "Erträge", "Zuschussbedarf"]})


def seite_investitionen() -> None:
    kopf("Investitionen", "Maßnahmen oberhalb der Wertgrenze aus allen Haushaltsplänen: Bau, Grundstücke, Ausstattung")
    inv = lade("investitionen")
    inv = inv[inv["art"] == "Ansatz"]
    fassungen = sorted(inv["stand"].unique())
    c1, c2 = st.columns([3, 2])
    inv_stand = c1.selectbox("Haushaltsplan", fassungen, index=len(fassungen) - 1)
    i = inv[inv["stand"] == inv_stand]
    inv_jahre = sorted(i["jahr"].unique())
    inv_jahr = c2.selectbox("Jahr", inv_jahre, index=inv_jahre.index(jahr) if jahr in inv_jahre else len(inv_jahre) // 2)
    aus = i[(i["jahr"] == inv_jahr) & (i["richtung"] == "Auszahlung")]
    ein = i[(i["jahr"] == inv_jahr) & (i["richtung"] == "Einzahlung")]
    kpis([
        (f"Auszahlungen {inv_jahr}", mio(aus["betrag_eur"].sum(), 0), aus["typ"].iloc[0] if len(aus) else "", ""),
        ("davon Baumaßnahmen", mio(aus.loc[aus["zeile_nr"] == 4, "betrag_eur"].sum(), 0), "", ""),
        ("Einzahlungen", mio(ein["betrag_eur"].sum(), 0), "vor allem Fördermittel", ""),
        ("Maßnahmen", f"{aus['massnahme_nr'].nunique():,}".replace(",", "."), "mit Auszahlungen im Jahr", ""),
    ])
    links, rechts = st.columns(2, gap="medium")
    with links, karte(f"Nach Produktgruppe · {inv_jahr}"):
        g = aus.groupby("teilplan_nr", as_index=False)["betrag_eur"].sum()
        g["name"] = g["teilplan_nr"] + " " + g["teilplan_nr"].map(TP_NAME).fillna("")
        anteile(g, "name", "betrag_eur", farbe=AUFWAND, n=12)
    with rechts, karte(f"Nach Art · {inv_jahr}"):
        anteile(aus.groupby("zeile", as_index=False)["betrag_eur"].sum(), "zeile", "betrag_eur", farbe=AUFWAND)
    with karte("Alle Maßnahmen", "Suche nach Name oder Nummer"):
        suche = st.text_input("Suche", placeholder="z. B. Schule, Brücke, Oper, Radweg", label_visibility="collapsed")
        m = aus.groupby(["massnahme_nr", "massnahme", "teilplan_nr"], as_index=False).agg(
            betrag_eur=("betrag_eur", "sum"), bisher=("bisher_bereitgestellt_eur", "max"))
        if suche:
            m = m[m["massnahme"].str.contains(suche, case=False, regex=False) | m["massnahme_nr"].str.contains(suche, regex=False)]
            st.caption(f"{len(m)} Maßnahmen, zusammen {mio(m['betrag_eur'].sum())}")
        m = m.assign(betrag_eur=m["betrag_eur"] / 1e6, bisher=m["bisher"] / 1e6)
        st.dataframe(
            m.sort_values("betrag_eur", ascending=False).rename(columns={
                "massnahme_nr": "Nr.", "massnahme": "Maßnahme", "teilplan_nr": "Produktgruppe",
                "betrag_eur": f"Auszahlung {inv_jahr}", "bisher": "bisher bereitgestellt"}),
            hide_index=True, width="stretch",
            column_config={f"Auszahlung {inv_jahr}": st.column_config.NumberColumn(format="%.2f Mio. €"),
                           "bisher bereitgestellt": st.column_config.NumberColumn(format="%.2f Mio. €")})
    with karte("Verlauf einer Maßnahme", "Wie die Planung zwischen den Haushaltsplänen geändert wurde"):
        namen = inv.groupby("massnahme_nr", as_index=False).agg(massnahme=("massnahme", "last"), betrag_eur=("betrag_eur", "sum"))
        namen = namen.sort_values("betrag_eur", ascending=False)
        optionen = (namen["massnahme_nr"] + " " + namen["massnahme"]).tolist()
        wahl = st.selectbox("Maßnahme", optionen, label_visibility="collapsed")
        v = inv[(inv["massnahme_nr"] == wahl.split(" ", 1)[0]) & (inv["richtung"] == "Auszahlung")]
        v = v.groupby(["stand", "jahr", "typ"], as_index=False)["betrag_eur"].sum().assign(text=lambda x: x["betrag_eur"].map(mio))
        c = alt.Chart(v).mark_line(point=alt.OverlayMarkDef(size=45), strokeWidth=2).encode(
            x=JAHR_ACHSE, y=alt.Y("betrag_eur:Q", title="Mio. €", axis=MIO_ACHSE),
            color=alt.Color("stand:N", title="Haushaltsplan", scale=alt.Scale(scheme="viridis")),
            tooltip=["stand:N", "jahr:O", "typ:N", alt.Tooltip("text:N", title="Auszahlung")])
        zeige(c, 280)


def seite_plan_ist() -> None:
    kopf("Plan und Ist", "Wo die Stadt anders gewirtschaftet hat als geplant")
    ist_jahre = ueberblick[ueberblick["typ"].str.startswith("Ist")][["jahr", "stand", "typ"]].sort_values("jahr")
    paare = []
    for _, r in ist_jahre.iterrows():
        plaene = ueberblick[(ueberblick["jahr"] == r["jahr"]) & (ueberblick["typ"] == "Plan") & (ueberblick["stand"] < r["stand"])]
        if len(plaene):
            paare.append((int(r["jahr"]), r["stand"], r["typ"], plaene["stand"].max()))
    ist_jahr = st.selectbox("Jahr mit Rechnungsergebnis", [p[0] for p in paare], index=len(paare) - 1)
    _, ist_stand, ist_typ, plan_stand = next(p for p in paare if p[0] == ist_jahr)
    plan = ergebnisplan[(ergebnisplan["stand"] == plan_stand) & (ergebnisplan["jahr"] == ist_jahr)]
    ist = ergebnisplan[(ergebnisplan["stand"] == ist_stand) & (ergebnisplan["jahr"] == ist_jahr)]
    gruppe = ["produktbereich_nr"]
    vergleich = netto(plan, gruppe).merge(netto(ist, gruppe), on=gruppe, how="outer", suffixes=("_plan", "_ist")).fillna(0)

    def ergebnis(st_: str, typ_: str) -> float:
        u = ueberblick
        return float(u[(u["stand"] == st_) & (u["jahr"] == ist_jahr) & (u["typ"] == typ_)]["ergebnis_eur"].iloc[0])

    u_plan, u_ist = ergebnis(plan_stand, "Plan"), ergebnis(ist_stand, ist_typ)
    eintraege = []
    for sp, titel, gut in [("ertrag", "Erträge", True), ("aufwand", "Aufwendungen", False)]:
        i_, p_ = vergleich[f"{sp}_ist"].sum(), vergleich[f"{sp}_plan"].sum()
        eintraege.append((f"{titel} {ist_jahr} ({ist_typ})", mio(i_, 0),
                          f"{'+' if i_ >= p_ else ''}{mio(i_ - p_, 1)} gegenüber Plan", "gut" if (i_ >= p_) == gut else "schlecht"))
    eintraege.append((f"Jahresergebnis {ist_jahr}", mio(u_ist, 0), f"Plan: {mio(u_plan, 0)}", "gut" if u_ist >= u_plan else "schlecht"))
    kpis(eintraege)
    hinweis(f"Plan aus dem Haushalt {kurz(plan_stand)}, {ist_typ} aus dem Haushalt {kurz(ist_stand)}.")
    with karte("Abweichung je Produktbereich", "Zuschussbedarf: Ist minus Plan. Rot: mehr gebraucht als geplant"):
        vergleich["bereich"] = vergleich["produktbereich_nr"] + " " + vergleich["produktbereich_nr"].map(PB_NAME)
        vergleich["abweichung"] = vergleich["zuschuss_ist"] - vergleich["zuschuss_plan"]
        vergleich["text"] = vergleich["abweichung"].map(mio)
        c = alt.Chart(vergleich).mark_bar(cornerRadiusEnd=3).encode(
            y=alt.Y("bereich:N", sort="x", title=None, axis=alt.Axis(labelLimit=380)),
            x=alt.X("abweichung:Q", title="Mio. €", axis=MIO_ACHSE),
            color=alt.condition("datum.abweichung > 0", alt.value(AUFWAND), alt.value(ERTRAG)),
            tooltip=["bereich:N", alt.Tooltip("text:N", title="Abweichung")])
        zeige(c, 26 * len(vergleich))
    with karte("Wie sich die Planung verändert hat", "Jede Linie ein Haushaltsplan, Rauten = Rechnungsergebnisse"):
        linien = ueberblick[ueberblick["typ"] == "Plan"].assign(text=lambda d: d["ergebnis_eur"].map(mio))
        punkte = ueberblick[ueberblick["typ"] != "Plan"].assign(text=lambda d: d["ergebnis_eur"].map(mio))
        tt = ["stand:N", "jahr:O", "typ:N", alt.Tooltip("text:N", title="Jahresergebnis")]
        c = (
            alt.Chart(linien).mark_line(point=alt.OverlayMarkDef(size=25), strokeWidth=2).encode(
                x=JAHR_ACHSE, y=alt.Y("ergebnis_eur:Q", title="Mio. €", axis=MIO_ACHSE),
                color=alt.Color("stand:N", title="Haushaltsplan", scale=alt.Scale(scheme="viridis")), tooltip=tt)
            + alt.Chart(punkte).mark_point(filled=True, size=140, color="#111", shape="diamond").encode(
                x="jahr:O", y="ergebnis_eur:Q", tooltip=tt)
            + alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color="#98a2b3").encode(y="y:Q")
        )
        zeige(c, 380)


DATEIEN = {
    "ueberblick": "Erträge, Aufwendungen, Jahresergebnis und Steuern der Stadt je Fassung und Jahr",
    "ergebnisplan": "Teilergebnispläne je Produktbereich, Produktgruppe, Ertrags-/Aufwandsart und Jahr",
    "aemter": "dieselben Zahlen je Dezernat und Amt",
    "posten": "Einzelposten aus den Erläuterungen (Steuerarten, Zuweisungen, Umlagen …) mit Herkunft",
    "erlaeuterungen": "Erläuterungstexte der Stadt je Produktgruppe und Zeile",
    "steckbriefe": "Aufgaben, Zielgruppen, Rechtsgrundlagen und Ziele je Produktgruppe und Produkt (Band 3)",
    "kennzahlen": "Kennzahlen je Produkt (Schulen, Schüler*innen, Einsätze …) und Kosten/Leistungen (Band 3)",
    "investitionen": "Investitionsmaßnahmen je Finanzplanzeile und Jahr aus allen Haushaltsplänen",
    "kontrolle": "Jahresergebnis laut Gesamtergebnisplan gegen die Summe der ausgelesenen Teilpläne",
}


def seite_daten() -> None:
    kopf("Daten und Quellen", "Alle Tabellen als CSV, Prüfungen und Hinweise")
    with karte("Daten herunterladen"):
        # Links statt st.download_button: Der Download-Button scheitert unter stlite im Browser.
        st.markdown("\n".join(f"* [**{n}.csv**]({REPO}/raw/main/data/{n}.csv): {t}" for n, t in DATEIEN.items()))
    with karte("Kontrolle gegen die Summen der Stadt"):
        st.markdown(
            "Jede ausgelesene PDF-Tabelle wird gegen ihre Summenzeilen geprüft, jede Investitionsmaßnahme gegen ihren "
            "Saldo. Diese Tabelle vergleicht zusätzlich das Jahresergebnis aus dem Gesamtergebnisplan mit der Summe aller "
            "Teilpläne. Größere Unterschiede stehen so in den PDFs: In Ist-Spalten fehlen Buchungen in den Teilplänen, und "
            "im Haushalt 2025/2026 fehlt für 2027 bis 2029 der Produktbereich 18 als Teilplan."
        )
        st.dataframe(
            lade("kontrolle").rename(columns={"stand": "Fassung", "jahr": "Jahr", "typ": "Typ",
                                              "jahresergebnis_amtlich_eur": "amtlich (€)",
                                              "jahresergebnis_teilplaene_eur": "Teilpläne (€)", "differenz_eur": "Differenz (€)"}),
            hide_index=True, width="stretch",
            column_config={c: st.column_config.NumberColumn(format="%.0f") for c in ["amtlich (€)", "Teilpläne (€)", "Differenz (€)"]})
    with karte("Quellen und Lizenz"):
        st.markdown(
            "\n".join(f"* [{n}]({u})" for n, u in QUELLEN.items())
            + "\n\nCSV-Daten: Stadt Köln, [Datenlizenz Deutschland – Zero – Version 2.0](https://www.govdata.de/dl-de/zero-2-0); "
            "die Haushaltspläne sind amtliche Veröffentlichungen der Stadt Köln. "
            f"Aufbereitung und App: [mobil-koeln/koeln-haushalt]({REPO}), MIT-Lizenz. Inoffiziell."
        )
    with karte("Was man wissen sollte"):
        st.markdown(
            "* Beträge in Euro, **Erträge und Aufwendungen positiv**.\n"
            "* **Ist** gibt es für 2014, 2016, 2017, 2018, 2020, 2021 (vorläufig), 2023 und 2025; für 2019, 2022 und 2024 "
            "hat die Stadt das Rechnungsergebnis in keinem Haushaltsplan abgedruckt.\n"
            "* Die **Herkunft der Erträge** teilt die Steuern nach den Einzelposten der Produktgruppe 1601 auf (Plan); "
            "für Ist-Jahre wird diese Aufteilung auf die Ist-Summe übertragen. Vor 2019 gibt es keine Aufteilung.\n"
            "* **Kennzahlen und Steckbriefe** stammen aus Band 3 (Haushalte 2020/2021 bis 2027/2028), "
            "**Erläuterungen und Einzelposten** aus Band 1 (ab 2019).\n"
            "* **Schulbau** steht nicht in den Investitionen der Stadt, sondern im Wirtschaftsplan der Gebäudewirtschaft; "
            "die Stadt zahlt dafür Miete (Zeile 16 der Schulträgeraufgaben).\n"
            "* **Interne Leistungsbeziehungen** (Zeile 27) sind Verrechnungen zwischen Ämtern; sie zählen zum "
            "Zuschussbedarf eines Bereichs, nicht zu den Summen der Stadt."
        )


SEITE_UEBERBLICK = st.Page(seite_ueberblick, title="Überblick", icon=":material/space_dashboard:", default=True)
SEITE_EINNAHMEN = st.Page(seite_einnahmen, title="Woher das Geld kommt", icon=":material/savings:", url_path="einnahmen")
SEITE_AUSGABEN = st.Page(seite_ausgaben, title="Wohin das Geld geht", icon=":material/payments:", url_path="ausgaben")
SEITE_PG = st.Page(seite_produktgruppe, title="Produktgruppen", icon=":material/account_tree:", url_path="produktgruppen")
navigation = st.navigation({
    "Haushalt": [SEITE_UEBERBLICK, SEITE_EINNAHMEN, SEITE_AUSGABEN, SEITE_PG],
    "Weitere Ansichten": [
        st.Page(seite_aemter, title="Dezernate & Ämter", icon=":material/apartment:", url_path="aemter"),
        st.Page(seite_investitionen, title="Investitionen", icon=":material/construction:", url_path="investitionen"),
        st.Page(seite_plan_ist, title="Plan & Ist", icon=":material/compare_arrows:", url_path="plan-ist"),
        st.Page(seite_daten, title="Daten & Quellen", icon=":material/database:", url_path="daten"),
    ],
})
# Tests (AppTest) können nicht zwischen Funktionsseiten wechseln; sie wählen die Seite über den Session State.
TESTSEITEN = {"ueberblick": seite_ueberblick, "einnahmen": seite_einnahmen, "ausgaben": seite_ausgaben,
              "produktgruppen": seite_produktgruppe, "aemter": seite_aemter, "investitionen": seite_investitionen,
              "plan-ist": seite_plan_ist, "daten": seite_daten}
if st.session_state.get("testseite") in TESTSEITEN:
    TESTSEITEN[st.session_state["testseite"]]()
else:
    navigation.run()
