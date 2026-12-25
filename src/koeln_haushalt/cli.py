"""Kommandozeile: `haushalt fetch`, `haushalt build`."""

from __future__ import annotations

import argparse

from . import build, quellen


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="haushalt", description="Offenes Datenprodukt zum Haushalt der Stadt Köln")
    befehle = parser.add_subparsers(dest="befehl", required=True)
    fetch = befehle.add_parser("fetch", help="CSVs aus dem Open-Data-Portal und PDF-Haushaltspläne nach .cache/ laden")
    fetch.add_argument("--neu", action="store_true", help="auch vorhandene Dateien erneut laden")
    befehle.add_parser("build", help="Tabellen in data/ erzeugen")
    args = parser.parse_args(argv)

    if args.befehl == "fetch":
        quellen.laden(neu=args.neu)
        quellen.laden_pdf(neu=args.neu)
    elif args.befehl == "build":
        build.schreiben(build.bauen())


if __name__ == "__main__":
    main()
