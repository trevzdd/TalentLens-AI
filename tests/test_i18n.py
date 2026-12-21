"""Every interface language must have every text, with the same {placeholders}."""
import json
import re
from pathlib import Path

import pytest

from talentlens import i18n
from talentlens.storage import STATUSES

ROOT = Path(__file__).resolve().parents[1]
EN = i18n.catalogs()["en"]


def placeholders(text: str) -> list[str]:
    return sorted(re.findall(r"\{(\w+)\}", text))


@pytest.mark.parametrize("lang", sorted(i18n.catalogs()))
def test_locale_complete(lang):
    catalog = json.loads((i18n.LOCALES_DIR / f"{lang}.json").read_text(encoding="utf-8"))
    assert set(catalog) == set(EN), set(EN) ^ set(catalog)
    for key, text in EN.items():
        assert placeholders(catalog[key]) == placeholders(text), (lang, key)
        assert catalog[key].strip(), (lang, key)
    assert catalog["_language"] != "English" or lang == "en"


def test_every_key_used_in_code_exists():
    code = "\n".join(p.read_text(encoding="utf-8") for p in [ROOT / "app.py", *ROOT.glob("talentlens/**/*.py")])
    used = set(re.findall(r"""\bt\(\s*["']([a-z_]+\.[A-Za-z_]+)["']""", code))
    assert used, "no keys found"
    assert used - set(EN) == set()


def test_dynamic_keys_exist():
    from talentlens.cv_parser import parse_cv
    from talentlens.vocab import Vocabulary

    for status in STATUSES:
        assert f"status.{status}" in EN
    # every reason a file can be unreadable, as raised in text_extract.py
    source = (ROOT / "talentlens" / "text_extract.py").read_text(encoding="utf-8")
    codes = set(re.findall(r'UnreadableFile\("(\w+)"', source))
    assert {"broken", "no_text", "unsupported", "encrypted"} <= codes
    for code in codes:
        assert f"unreadable.{code}" in EN, code
    for state in ["open", "closed"]:
        assert f"vacancy.state_{state}" in EN
    for code in ["no_skills", "no_experience", "no_languages"]:
        assert f"jobnote.{code}" in EN
    notes = parse_cv("", "x.txt", Vocabulary()).notes + ["experience_from_dates"]
    for code in notes:
        assert f"note.{code}" in EN


def test_browser_language_and_fallback():
    assert i18n.pick_language("ru-RU") == "ru"
    assert i18n.pick_language("pt_BR") == "pt"
    assert i18n.pick_language("xx-YY") == "en"
    assert i18n.pick_language(None) == "en"
    assert i18n.pick_language("sw-KE", fallback="fr") == "fr"  # admin's language when the browser's is missing
    assert i18n.pick_language("de-AT", fallback="fr") == "de"
    assert i18n.pick_language(None, fallback="xx") == "en"
    assert i18n.translate("ru", "no.such.key") == "no.such.key"
    assert i18n.translate("ru", "sidebar.base_size", n=5) == "Кандидатов в базе: 5"


@pytest.mark.parametrize("lang", sorted(i18n.catalogs()))
def test_languages_shown_in_any_interface_language_read_back(lang, vocab):
    """The candidate card shows languages in the interface language; saving must read them back."""
    from talentlens.vocab import display_language, format_languages

    native = i18n.catalogs()[lang]["level.native"]
    shown = f"{display_language('English', lang)} (B2), {display_language('Spanish', lang)} ({native})"
    assert format_languages(vocab.parse_languages(shown)) == "English (B2), Spanish (Native)", shown


@pytest.mark.parametrize("lang", sorted(i18n.catalogs()))
def test_shortlist_download_headers_differ(lang):
    """The Excel/CSV shortlist is built from these headers; two equal ones would lose a column."""
    c = i18n.catalogs()[lang]
    headers = ["#"] + [c[k] for k in [
        "field.name", "field.id", "result.score", "result.has_all_must", "result.matched_skills",
        "result.missing_skills", "result.matched_nice", "result.matched_languages", "result.languages_to_check",
        "result.missing_languages", "field.experience", "field.status", "field.email", "field.phone",
    ]] + [c["result.points_column"].format(part=c[f"result.{p}_points"]) for p in ["must", "nice", "language", "experience"]]
    assert len(set(headers)) == len(headers), [h for h in headers if headers.count(h) > 1]
