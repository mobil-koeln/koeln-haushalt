"""Lädt die Rohdaten des Haushaltsplans aus dem Kölner Open-Data-Portal nach .cache/."""

from __future__ import annotations

from pathlib import Path

import requests

from .config import AUSGABEN, CACHE, FILES_URL, USER_AGENT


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
