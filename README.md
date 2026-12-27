# Haushalt · Köln

<p align="center">
<img src="https://img.shields.io/badge/Jahre-2014%E2%80%932031-30363D?style=for-the-badge&labelColor=111111" alt="Jahre: 2014–2031">
<img src="https://img.shields.io/badge/Aufwendungen%202026-6.702%20Mio.%20%E2%82%AC-E2001A?style=for-the-badge&labelColor=111111" alt="Aufwendungen 2026: 6.702 Mio. €">
<img src="https://img.shields.io/badge/Haushaltspl%C3%A4ne-2016%2F17%E2%80%932027%2F28-30363D?style=for-the-badge&labelColor=111111" alt="Haushaltspläne 2016/17 bis 2027/28">
</p>

Ein offenes Datenprodukt zum **Haushalt der Stadt Köln**. Als CSV gibt es nur die Haushaltspläne 2016/2017 und 2018
im [Open-Data-Portal](https://www.offenedaten-koeln.de). Alle späteren Pläne (2019 bis 2027/2028) veröffentlicht die
Stadt nur als [PDF](https://www.stadt-koeln.de/artikel/60791/index.html). Dieses Projekt liest die Tabellen aus den
PDFs aus, prüft jede gegen ihre Summenzeilen und bringt alles in eine durchgehende Reihe von 2014 bis 2031.

* **Interaktives Dashboard:** [mobil-koeln.github.io/koeln-haushalt](https://mobil-koeln.github.io/koeln-haushalt/),
  eine Streamlit-App, die mit [stlite](https://github.com/whitphx/stlite) komplett im Browser läuft.
* **Erkunden:** Klick für Klick vom ganzen Haushalt über Produktbereich und Produktgruppe bis zum einzelnen Zuschuss,
  auf jeder Stufe mit Wechsel zwischen Einnahmen und Ausgaben. Jede Stelle hat eine eigene URL zum Teilen, auch mit
  Jahr, z. B. `erkunden?jahr=2023`.
* **Woher das Geld kommt:** Erträge nach Herkunft: eigene Steuern der Stadt (Gewerbe-, Grund-, Hundesteuer …),
  Anteile an Einkommen- und Umsatzsteuer, Schlüsselzuweisungen und weitere Zuweisungen von Land, Bund und EU,
  Gebühren und Entgelte (z. B. für Reisepässe), Kostenerstattungen und Finanzerträge, bis hinunter zu den
  Einzelposten aus den Erläuterungen.
* **Wohin das Geld geht:** Aufwendungen nach Art (Personal, Transfers, Mieten …), Produktbereich und Einzelposten.
* **Steckbrief je Produktgruppe:** Aufgabe, Zielgruppe, Rechtsgrundlage und Ziele, die Produkte mit Kosten und
  Kennzahlen (z. B. 144 Grundschulen mit 39.280 Schüler\*innen im Plan 2026), Investitionsmaßnahmen und die
  Erläuterungen der Stadt zu jeder Zeile.
* **Dezernate & Ämter, Investitionen, Plan & Ist:** dieselben Zahlen nach Organisation, rund 1.500
  Investitionsmaßnahmen aus allen Haushaltsplänen und für jedes Jahr mit Rechnungsergebnis der Vergleich mit dem Plan.
* **Offene Daten:** alle Tabellen als CSV in [`data/`](data).

## Auf einen Blick

Je Jahr das Rechnungsergebnis (Ist), sonst der Plan aus dem neuesten Haushaltsplan.

| Jahr | Typ | Fassung | Erträge | Aufwendungen | Jahresergebnis | davon Steuern |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: |
| 2014 | Ist | HH 2016/2017 | 3.669,3 Mio. € | 3.915,6 Mio. € | −246,3 Mio. € | 1.816,7 Mio. € |
| 2015 | Plan | HH 2016/2017 | 3.651,6 Mio. € | 3.926,6 Mio. € | −275,0 Mio. € | 1.951,1 Mio. € |
| 2016 | Ist | HH 2018 | 4.394,3 Mio. € | 4.241,9 Mio. € | +152,3 Mio. € | 2.263,6 Mio. € |
| 2017 | Ist | HH 2019 | 4.379,1 Mio. € | 4.416,9 Mio. € | −37,9 Mio. € | 2.319,4 Mio. € |
| 2018 | Ist | HH 2020/2021 | 4.456,8 Mio. € | 4.539,9 Mio. € | −83,1 Mio. € | 2.304,9 Mio. € |
| 2019 | Plan | HH 2020/2021 | 4.750,3 Mio. € | 4.887,6 Mio. € | −137,3 Mio. € | 2.518,0 Mio. € |
| 2020 | Ist | HH 2022 | 5.910,1 Mio. € | 5.677,3 Mio. € | +232,8 Mio. €¹ | 2.421,0 Mio. € |
| 2021 | Ist (vorläufig) | HH 2023/2024 | 5.298,4 Mio. € | 5.152,8 Mio. € | +145,6 Mio. € | 2.647,0 Mio. € |
| 2022 | Plan | HH 2023/2024 | 5.240,3 Mio. € | 5.277,7 Mio. € | −37,4 Mio. € | 2.515,2 Mio. € |
| 2023 | Ist | HH 2025/2026 | 5.918,8 Mio. € | 5.928,0 Mio. € | −9,2 Mio. € | 2.979,4 Mio. € |
| 2024 | Plan | HH 2025/2026 | 5.631,7 Mio. € | 5.917,7 Mio. € | −286,0 Mio. € | 2.837,6 Mio. € |
| 2025 | Ist | HH 2027/2028 | 6.211,9 Mio. € | 6.879,1 Mio. € | −667,2 Mio. € | 2.967,7 Mio. € |
| 2026 | Plan | HH 2027/2028 | 6.213,1 Mio. € | 6.701,9 Mio. € | −488,8 Mio. € | 3.166,7 Mio. € |
| 2027 | Plan | HH 2027/2028 | 6.508,0 Mio. € | 7.300,5 Mio. € | −792,5 Mio. € | 3.335,8 Mio. € |
| 2028 | Plan | HH 2027/2028 | 6.643,5 Mio. € | 7.562,4 Mio. € | −918,8 Mio. € | 3.437,5 Mio. € |
| 2029 | Plan | HH 2027/2028 | 6.837,3 Mio. € | 7.806,8 Mio. € | −969,4 Mio. € | 3.548,1 Mio. € |
| 2030 | Plan | HH 2027/2028 | 6.999,8 Mio. € | 7.883,8 Mio. € | −884,1 Mio. € | 3.657,8 Mio. € |
| 2031 | Plan | HH 2027/2028 | 7.285,1 Mio. € | 7.959,0 Mio. € | −673,8 Mio. € | 3.825,6 Mio. € |

¹ Summe der Teilpläne. Der Gesamtergebnisplan der Stadt nennt für 2020 +154,3 Mio. €; die Teilpläne im selben PDF
enthalten 78,6 Mio. € mehr (siehe [Kontrolle](#kontrolle)).

2025 lag das Ergebnis mit −667,2 Mio. € um 267,8 Mio. € unter dem Plan von −399,3 Mio. €, vor allem durch höhere
Aufwendungen. Für 2027 bis 2030 plant die Stadt jedes Jahr ein Defizit von mehr als 790 Mio. €.

> [!IMPORTANT]
> **Für 2019, 2022 und 2024 gibt es kein Rechnungsergebnis.** Die Haushaltspläne drucken jeweils nur das Ergebnis des
> Vorvorjahres ab, und auf diese drei Jahre fiel kein Plan. Das Ist 2021 ist vorläufig.

## Daten

Alle Beträge in Euro. Erträge und Aufwendungen sind **positiv** angegeben.

| Datei | Inhalt | Zeilen |
| :--- | :--- | ---: |
| [`ueberblick.csv`](data/ueberblick.csv) | Erträge, Aufwendungen, Jahresergebnis und Steuern der Stadt je Fassung, Jahr und Typ | 53 |
| [`ergebnisplan.csv`](data/ergebnisplan.csv) | Teilergebnispläne je Produktbereich, Produktgruppe, Ertrags-/Aufwandsart und Jahr | 41.941 |
| [`aemter.csv`](data/aemter.csv) | dieselben Zahlen je Dezernat und Amt | 30.473 |
| [`investitionen.csv`](data/investitionen.csv) | Investitionsmaßnahmen über der Wertgrenze je Finanzplanzeile und Jahr, aus allen Haushaltsplänen | 26.490 |
| [`posten.csv`](data/posten.csv) | Einzelposten aus den Tabellen der Erläuterungen (Steuerarten, Zuweisungen, Zuschüsse, Umlagen …) mit Herkunft (`quelle`) | 12.029 |
| [`erlaeuterungen.csv`](data/erlaeuterungen.csv) | Erläuterungstexte der Stadt je Produktgruppe, Plan und Zeile (ab HH 2019) | 3.237 |
| [`steckbriefe.csv`](data/steckbriefe.csv) | Aufgabe, Zielgruppe, Rechtsgrundlage, Ziele und Beschreibung je Produktgruppe und Produkt (Band 3, ab HH 2020/2021) | 1.393 |
| [`kennzahlen.csv`](data/kennzahlen.csv) | Kennzahlen je Produkt (Schulen, Schüler\*innen, OGS-Plätze, Einsätze …) sowie Kosten und Leistungen (Band 3) | 56.133 |
| [`kontrolle.csv`](data/kontrolle.csv) | Jahresergebnis laut Gesamtergebnisplan gegen die Summe der ausgelesenen Teilpläne | 40 |

Wichtige Spalten:

* `stand`: der Haushaltsplan, aus dem die Zahl stammt, von `HH 2016/2017` bis `HH 2027/2028`. Jeder Plan enthält
  sechs oder sieben Jahre; dasselbe Jahr kommt deshalb in mehreren Fassungen vor.
* `typ`: `Ist` (Rechnungsergebnis), `Ist (vorläufig)` oder `Plan` (Ansatz bzw. Mittelfristplanung).
* `art`: `Ertrag`, `Aufwand` oder `Intern`. Interne Leistungsbeziehungen (Zeile 27) sind Verrechnungen zwischen Ämtern
  und heben sich stadtweit auf.
* `quelle` (in `posten.csv`): `Eigene Steuern`, `Anteil an Bundes-/Landessteuern`, `Land NRW`, `Bund`, `EU`,
  `Sonstige Zuwendungen`, `Gebühren und Entgelte`, `Kostenerstattungen`, `Finanzerträge` oder `Sonstige Erträge`,
  nach Zeile und Bezeichnung zugeordnet. Aufwandsposten haben keine Quelle.
* `schluessel` (in `kennzahlen.csv`): vereinheitlichte Bezeichnung, damit dieselbe Kennzahl über mehrere Band-3-Fassungen
  verbunden werden kann (z. B. „Schüler/innen“ und „Schüler\*innen“).

## Wie die PDFs ausgelesen werden

1. `pdftotext -layout` (Poppler) wandelt jeden Band in Text mit erhaltenem Spaltenlayout um.
2. Jede Seite mit der Überschrift „Teilergebnisplan“ wird als Tabelle gelesen: Kopf (Produktgruppe bzw. Amt),
   Jahresspalten (Ergebnis, Plan, Mittelfristplanung) und die Zeilen 1 bis 29 des NKF-Musters.
3. **Jede Tabelle wird gegen ihre eigenen Summenzeilen geprüft** (ordentliche Erträge, Aufwendungen, Ergebnisse bis
   zum Jahresergebnis). Passt eine Summe nicht, bricht der Build ab. Einzige Ausnahme: Stimmt das Jahresergebnis, aber
   eine Zwischensumme nicht, ist die Zwischensumme im PDF falsch gedruckt. Das wird als Hinweis ausgegeben (bisher
   einmal: HH 2027/2028, Amt 37, Zeile 26 im Jahr 2028).
4. Die Summe aller Produktgruppen wird mit dem Gesamtergebnisplan der Stadt verglichen (`kontrolle.csv`).
5. **Investitionen** (Teilfinanzplan B, Band 1): Jede Maßnahme wird gegen ihren Saldo geprüft. Bei rund 3.000 Zeilen je
   Plan passen bisher zwei nicht; eine davon (HH 2022, 4050-0301-0-0001) ist im PDF falsch gedruckt.
6. **Erläuterungen** (Band 1): der Text zu jeder Zeile, dazu die Tabellen darin als Einzelposten. Diese Tabellen liest
   [pdfplumber](https://github.com/jsvine/pdfplumber) zellgenau über die gezeichneten Linien, auch über Seitenumbrüche
   hinweg. In `erlaeuterungen.csv` stehen ihre Zeilen als Zellen mit ` | ` dazwischen. Summenzeilen kommen nicht in
   `posten.csv`. Die Steuerposten der Produktgruppe 1601 ergeben die Summe der Zeile 1 auf 1 % genau.
7. **Steckbriefe und Kennzahlen** (Band 3): Aufgabe, Ziele und Kennzahlen je Produktgruppe und Produkt.

Die Herkunft der Erträge in der App teilt die Steuern (Zeile 1) nach den Einzelposten der Produktgruppe 1601 auf und
nimmt die Schlüsselzuweisungen aus Zeile 2 heraus. Für Ist-Jahre wird die Aufteilung aus dem Plan auf die Ist-Summe
übertragen; vor 2019 gibt es keine Aufteilung.

### Kontrolle

Bei allen Planjahren liegt die Summe der Teilpläne höchstens 14 € neben dem Gesamtergebnisplan (Rundung), mit zwei
Ausnahmen, die so in den PDFs stehen: Im HH 2025/2026 fehlt für 2027 bis 2029 der Produktbereich 18 (Bezirksorientierte
Mittel, rund 1,4 Mio. € im Jahr) als Teilplan, und im HH 2019 weicht der fortgeschriebene Plan 2018 um 0,5 Mio. € ab.
In den Ist-Spalten fehlen in den Teilplänen teils Buchungen, die im Gesamtergebnis enthalten sind: 2017 0,07 Mio. €,
2018 0,03 Mio. €, 2020 78,6 Mio. €, 2021 0,06 Mio. €; 2023 und 2025 stimmen auf den Euro.

## Selbst ausführen

Voraussetzungen: [uv](https://docs.astral.sh/uv/) und Poppler (`brew install poppler` bzw. `apt install poppler-utils`).

```sh
make setup   # Abhängigkeiten installieren
make update  # CSVs und PDFs laden (.cache/, rund 300 MB) und data/ neu erzeugen
make app     # Streamlit-App lokal: http://localhost:8501
make site    # GitHub-Pages-Fassung (stlite) lokal: http://localhost:8000
make test    # Tests
```

Die App liest nur `data/`. Der Workflow [`pages.yml`](.github/workflows/pages.yml) kopiert `site/index.html` und
`streamlit_app.py` auf GitHub Pages und legt `data/` gzip-komprimiert daneben (rund 2,3 MB statt 28 MB); stlite lädt
dort Python (Pyodide) und Streamlit in den Browser.

## Quellen und Lizenz

* [Haushaltsplan 2016/2017 Stadt Köln](https://www.offenedaten-koeln.de/dataset/haushaltsplan-2016-2017-stadt-koeln) (CSV)
* [Haushaltsplan Köln 2018](https://www.offenedaten-koeln.de/dataset/haushaltsplan-koeln-2018) (CSV)
* [Haushaltspläne 2019 bis 2027/2028](https://www.stadt-koeln.de/artikel/60791/index.html) (PDF, Band 1 bis 3;
  die genauen Dateien stehen in [`config.py`](src/koeln_haushalt/config.py))

CSV-Daten: Stadt Köln, [Datenlizenz Deutschland – Zero – Version 2.0](https://www.govdata.de/dl-de/zero-2-0). Die
Haushaltspläne sind amtliche Veröffentlichungen der Stadt Köln; die PDFs selbst liegen nicht im Repository.
Code: [MIT](LICENSE). Inoffiziell, nicht von der Stadt Köln.
