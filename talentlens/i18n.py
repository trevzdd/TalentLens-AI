"""Interface translations.

Each language is one JSON file in talentlens/locales/, named by its code
(en.json, ru.json, ...). English is the reference: a text missing from
another language is shown in English. To add a language, copy en.json to
<code>.json, translate the values (keep the {placeholders}), and restart.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

LOCALES_DIR = Path(__file__).parent / "locales"
DEFAULT = "en"
RTL = {"ar", "he", "fa", "ur"}


@lru_cache(maxsize=1)
def catalogs() -> dict[str, dict[str, str]]:
    out = {}
    for path in sorted(LOCALES_DIR.glob("*.json")):
        out[path.stem] = json.loads(path.read_text(encoding="utf-8"))
    return out


def languages() -> dict[str, str]:
    """{code: name of the language in itself}, English first."""
    cats = catalogs()
    codes = [DEFAULT] + sorted(c for c in cats if c != DEFAULT)
    return {c: cats[c].get("_language", c) for c in codes if c in cats}


def pick_language(browser_locale: str | None, fallback: str = DEFAULT) -> str:
    """The interface language closest to the browser's ('ru-RU' -> 'ru'), else the fallback."""
    if browser_locale:
        code = browser_locale.replace("_", "-").split("-")[0].lower()
        if code in catalogs():
            return code
    return fallback if fallback in catalogs() else DEFAULT


def translate(lang: str, key: str, **values) -> str:
    cats = catalogs()
    text = cats.get(lang, {}).get(key) or cats[DEFAULT].get(key) or key
    try:
        return text.format(**values) if values else text
    except (KeyError, IndexError, ValueError):
        return text
