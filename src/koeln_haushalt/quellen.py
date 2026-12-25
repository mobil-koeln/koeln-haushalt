"""Lädt die Rohdaten des Haushaltsplans aus dem Kölner Open-Data-Portal nach .cache/."""

from __future__ import annotations

from pathlib import Path

import requests

from .config import AUSGABEN, CACHE, FILES_URL, PDF_BAENDE, PDF_URL, USER_AGENT


def cache_pfad(dateiname: str) -> Path:
    return CACHE / dateiname.replace("%25", "%")


def laden(neu: bool = False) -> list[Path]:
    """Lädt alle CSV-Dateien; vorhandene Dateien werden nur mit neu=True erneut geladen."""
    CACHE.mkdir(exist_ok=True)
    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT
    pfade = []
    for ausgabe in AUSGABEN:
        for dateiname in ausgabe.dateien().values():
            ziel = cache_pfad(dateiname)
            if neu or not ziel.exists():
                antwort = session.get(FILES_URL + dateiname, timeout=180)
                antwort.raise_for_status()
                ziel.write_bytes(antwort.content)
                print(f"geladen: {ziel.name} ({len(antwort.content) / 1024:.0f} KB)")
            pfade.append(ziel)
    return pfade


def pdf_pfad(name: str) -> Path:
    return CACHE / "pdf" / name


def text_pfad(name: str) -> Path:
    return CACHE / "txt" / name.replace(".pdf", ".txt")


def laden_pdf(neu: bool = False) -> list[Path]:
    """Lädt die PDF-Haushaltspläne ab 2019 (zusammen rund 300 MB) nach .cache/pdf/."""
    (CACHE / "pdf").mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT
    pfade = []
    for band in PDF_BAENDE:
        ziel = pdf_pfad(band.name)
        if neu or not ziel.exists():
            with session.get(PDF_URL + band.datei, timeout=900, stream=True) as antwort:
                antwort.raise_for_status()
                teil = ziel.with_suffix(".part")
                with teil.open("wb") as f:
                    for block in antwort.iter_content(1 << 20):
                        f.write(block)
                teil.rename(ziel)
            print(f"geladen: {ziel.name} ({ziel.stat().st_size / 1e6:.0f} MB)")
        pfade.append(ziel)
    return pfade
