# Haushalt · Köln

<p align="center">
<img src="https://img.shields.io/badge/Jahre-2014%E2%80%932021-30363D?style=for-the-badge&labelColor=111111" alt="Jahre: 2014–2021">
<img src="https://img.shields.io/badge/Aufwendungen%202018-4.592%20Mio.%20%E2%82%AC-E2001A?style=for-the-badge&labelColor=111111" alt="Aufwendungen 2018: 4.592 Mio. €">
<img src="https://img.shields.io/badge/Lizenz%20Daten-DL--DE%20Zero%202.0-30363D?style=for-the-badge&labelColor=111111" alt="Lizenz der Daten: DL-DE Zero 2.0">
</p>

Ein offenes Datenprodukt zum **Haushalt der Stadt Köln**. Die Stadt veröffentlicht ihre Haushaltspläne 2016/2017 und
2018 als CSV im [Open-Data-Portal](https://www.offenedaten-koeln.de), verteilt auf Dateien mit wechselnden Spalten,
Zeichensätzen und Vorzeichen. Dieses Projekt bringt sie in vier saubere Tabellen und zeigt in einer interaktiven App,
**woher das Geld kommt, wofür es ausgegeben wird und was die Stadt investiert**.

* **Interaktive App:** [mobil-koeln.github.io/koeln-haushalt](https://mobil-koeln.github.io/koeln-haushalt/), eine
  Streamlit-App, die mit [stlite](https://github.com/whitphx/stlite) komplett im Browser läuft.
* **Wofür:** Aufwendungen, Erträge und Zuschussbedarf je Produktbereich und Teilplan, z. B. Soziale Hilfen oder Schulen.
* **Wer:** dieselben Zahlen je Dezernat und Amt.
* **Investitionen:** rund 650 Einzelmaßnahmen mit Ansätzen je Jahr, durchsuchbar.
* **Plan & Ist:** wo die Stadt 2016 anders gewirtschaftet hat als geplant und wie sich die Planung geändert hat.
* **Offene Daten:** alle Tabellen als CSV in [`data/`](data).

## Auf einen Blick

| Jahr | Typ | Fassung | Erträge | Aufwendungen | Jahresergebnis | davon Steuern |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: |
| 2014 | Ist | HH 2016/2017 | 3.669,3 Mio. € | 3.915,6 Mio. € | −246,3 Mio. € | 1.816,7 Mio. € |
| 2015 | Plan | HH 2016/2017 | 3.651,6 Mio. € | 3.926,6 Mio. € | −275,0 Mio. € | 1.951,1 Mio. € |
| 2016 | Ist | HH 2018 | 4.394,3 Mio. € | 4.241,9 Mio. € | +152,3 Mio. € | 2.263,6 Mio. € |
| 2017 | Plan | HH 2018 | 4.212,7 Mio. € | 4.441,9 Mio. € | −229,2 Mio. € | 2.199,5 Mio. € |
| 2018 | Plan | HH 2018 | 4.467,4 Mio. € | 4.591,9 Mio. € | −124,6 Mio. € | 2.348,7 Mio. € |
| 2019 | Plan | HH 2018 | 4.578,5 Mio. € | 4.798,1 Mio. € | −219,6 Mio. € | 2.409,4 Mio. € |
| 2020 | Plan | HH 2018 | 4.684,3 Mio. € | 4.797,7 Mio. € | −113,4 Mio. € | 2.473,3 Mio. € |
| 2021 | Plan | HH 2018 | 4.776,0 Mio. € | 4.902,4 Mio. € | −126,3 Mio. € | 2.546,2 Mio. € |

Geplant war für 2016 ein Defizit von 214,6 Mio. €; im Ist stand ein Überschuss von 152,3 Mio. €, vor allem durch
höhere Erträge.

> [!IMPORTANT]
> **Die Reihe endet mit der Planung bis 2021.** Neuere Haushaltspläne veröffentlicht die Stadt nur als PDF, nicht als
> CSV. Ein Ist gibt es nur für 2014 und 2016, alle anderen Jahre sind Planzahlen.

## Daten

Alle Beträge in Euro. Erträge und Aufwendungen sind **positiv** angegeben, in den Rohdaten stehen Erträge mit Minus.

| Datei | Inhalt | Zeilen |
| :--- | :--- | ---: |
| [`ueberblick.csv`](data/ueberblick.csv) | Erträge, Aufwendungen, Jahresergebnis und Steuern der Stadt je Fassung, Jahr und Typ | 13 |
| [`ergebnisplan.csv`](data/ergebnisplan.csv) | Teilergebnispläne je Produktbereich, Teilplan, Ertrags-/Aufwandsart und Jahr | 10.322 |
| [`aemter.csv`](data/aemter.csv) | dieselben Zahlen je Dezernat und Amt | 7.104 |
| [`investitionen.csv`](data/investitionen.csv) | Investitionsmaßnahmen über der Wertgrenze je Finanzplanzeile, Art und Jahr | 6.541 |

Wichtige Spalten:

* `stand`: die Fassung des Haushaltsplans, aus der die Zahl stammt (`HH 2016/2017` oder `HH 2018`).
* `typ`: `Ist` (Rechnungsergebnis) oder `Plan` (Ansatz bzw. Planung für Folgejahre).
* `art` im Ergebnisplan: `Ertrag`, `Aufwand` oder `Intern`. Interne Leistungsbeziehungen (Zeile 27) sind
  Verrechnungen zwischen Ämtern und heben sich stadtweit auf.
* `art` bei Investitionen: `Ansatz` oder `Verpflichtungsermächtigung` (Zusage für spätere Jahre, kein Geldfluss im Jahr).

## Selbst ausführen

Voraussetzung: [uv](https://docs.astral.sh/uv/).

```sh
make setup   # Abhängigkeiten installieren
make update  # Rohdaten laden (.cache/) und data/ neu erzeugen
make app     # Streamlit-App lokal: http://localhost:8501
make site    # GitHub-Pages-Fassung (stlite) lokal: http://localhost:8000
make test    # Tests
```

Die App liest nur `data/`. Der Workflow [`pages.yml`](.github/workflows/pages.yml) kopiert `site/index.html`,
`streamlit_app.py` und `data/` auf GitHub Pages; stlite lädt dort Python (Pyodide) und Streamlit in den Browser.

## Quellen und Lizenz

* [Haushaltsplan 2016/2017 Stadt Köln](https://www.offenedaten-koeln.de/dataset/haushaltsplan-2016-2017-stadt-koeln)
* [Haushaltsplan Köln 2018](https://www.offenedaten-koeln.de/dataset/haushaltsplan-koeln-2018)

Daten: Stadt Köln, [Datenlizenz Deutschland – Zero – Version 2.0](https://www.govdata.de/dl-de/zero-2-0).
Code: [MIT](LICENSE). Inoffiziell, nicht von der Stadt Köln.
