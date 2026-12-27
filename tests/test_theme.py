"""Das helle Design muss lokal und auf der Website fest eingestellt sein, sonst mischt der Dunkelmodus dunkle Widgets hinein."""

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_helles_theme_lokal_und_auf_der_website_gleich():
    lokal = tomllib.loads((ROOT / ".streamlit/config.toml").read_text(encoding="utf-8"))["theme"]
    website = dict(re.findall(r'"theme\.(\w+)": "([^"]+)"', (ROOT / "site/index.html").read_text(encoding="utf-8")))
    assert lokal["base"] == "light" and website == lokal
