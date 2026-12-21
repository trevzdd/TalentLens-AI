"""Realistic CVs in many languages and layouts (see cv_corpus.py) must be read correctly."""
import pytest

from conftest import FIXTURES, TODAY
from cv_corpus import CORPUS, build_docx
from talentlens.cv_parser import parse_cv_file


@pytest.mark.parametrize("cv", CORPUS, ids=[cv["id"] for cv in CORPUS])
def test_corpus_cv(cv, vocab):
    content = build_docx(cv["blocks"]) if "blocks" in cv else (FIXTURES / cv["file"]).read_bytes()
    parsed, _ = parse_cv_file(cv["file"], content, vocab, today=TODAY)
    expect = cv["expect"]
    for field in ("name", "position", "email", "phone"):
        if field in expect:
            assert getattr(parsed, field) == expect[field], field
    assert parsed.experience == pytest.approx(expect["experience"], abs=0.05)
    assert expect["skills"] <= set(parsed.skills), sorted(expect["skills"] - set(parsed.skills))
    assert set(parsed.languages) == expect["languages"]


# The same CVs saved by an office suite as old Word (.doc), OpenDocument (.odt) and web page (.html).
SAVED_AS = {
    "toshmatov_malumotnoma.doc": "uz_cyrillic_malumotnoma",
    "lebenslauf_schneider.odt": "german_lebenslauf_tables",
    "karimova_malumotnoma.html": "uz_latin_malumotnoma",
}


@pytest.mark.parametrize("file_name", sorted(SAVED_AS))
def test_other_file_formats(file_name, vocab):
    cv = next(c for c in CORPUS if c["id"] == SAVED_AS[file_name])
    parsed, _ = parse_cv_file(file_name, (FIXTURES / file_name).read_bytes(), vocab, today=TODAY)
    expect = cv["expect"]
    assert parsed.name == expect["name"]
    assert parsed.experience == pytest.approx(expect["experience"], abs=0.05)
    assert expect["skills"] <= set(parsed.skills)
    assert set(parsed.languages) == expect["languages"]
