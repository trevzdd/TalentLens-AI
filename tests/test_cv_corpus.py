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
