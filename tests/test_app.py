"""Open every page of the real app, in several languages, with and without data."""
import pytest
from streamlit.testing.v1 import AppTest

from talentlens.storage import Store

PAGES = ["candidates", "vacancies", "search", "analytics", "settings"]


def page_script(page: str, lang: str) -> None:
    import streamlit as st

    from talentlens.ui import analytics_page, candidates, common, search, settings_page, vacancies

    st.session_state.lang = lang
    common.apply_style()
    common.sidebar()
    {
        "candidates": candidates, "vacancies": vacancies, "search": search,
        "analytics": analytics_page, "settings": settings_page,
    }[page].render()


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("TALENTLENS_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("TALENTLENS_PASSWORD", raising=False)
    return tmp_path


def run(page: str, lang: str) -> AppTest:
    at = AppTest.from_function(page_script, args=(page, lang), default_timeout=60)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


@pytest.mark.parametrize("page", PAGES)
def test_pages_with_empty_base(data_dir, page):
    for lang in ["en", "ru", "ar"]:
        run(page, lang)


@pytest.mark.parametrize("page", PAGES)
def test_pages_with_data(data_dir, page):
    s = Store(data_dir / "talentlens.sqlite")
    s.add_candidates([
        {"name": "Анна Петрова", "skills": "Python, SQL", "languages": "English (B2)", "experience": 4,
         "source": "LinkedIn", "status": "Applied"},
        {"name": "John Smith", "skills": "Excel", "languages": "", "experience": 1, "status": "Applied"},
    ])
    vid = s.save_vacancy({"title": "Data Analyst", "must_skills": "Python, SQL", "languages": "English (B2)",
                          "min_experience": 2})
    s.set_status(["C0001"], "Interview", vacancy_id=vid)
    for lang in ["en", "zh", "es"]:
        at = run(page, lang)
        if page == "search" and lang == "en":
            assert any("Shortlist: 1 of 2" in c.value for c in at.caption)


def test_whole_app_starts_in_browser_language(data_dir):
    at = AppTest.from_file("../app.py", default_timeout=60)
    at.query_params["lang"] = "kk"
    at.run()
    assert not at.exception
    assert at.title[0].value == "Үміткерлер"


def test_password(data_dir, monkeypatch):
    monkeypatch.setenv("TALENTLENS_PASSWORD", "secret")
    at = AppTest.from_file("../app.py", default_timeout=60)
    at.run()
    assert not at.title or at.title[0].value == "TalentLens"
    at.text_input[0].input("wrong")
    at.button[0].click().run()
    assert at.error and not at.dataframe
    at.text_input[0].input("secret")
    at.button[0].click().run()
    assert not at.exception and not at.error


def test_blind_screening_hides_names_and_contacts(data_dir):
    s = Store(data_dir / "talentlens.sqlite")
    s.add_candidates([{"name": "Анна Петрова", "skills": "Python, SQL", "languages": "English (B2)",
                       "experience": 4, "email": "anna@example.com", "status": "Applied"}])
    s.save_vacancy({"title": "Data Analyst", "must_skills": "Python, SQL", "min_experience": 2})
    at = run("search", "en")
    explain = next(sb for sb in at.selectbox if sb.label == "Why this score?")
    assert explain.options == ["Анна Петрова — 100"]
    assert any("anna@example.com" in m.value for m in at.markdown)
    assert [b.label for b in at.get("download_button")][:2] == [
        "⬇ Download shortlist (Excel)", "⬇ Download shortlist (CSV)"]

    at.toggle[0].set_value(True).run()
    assert not at.exception
    explain = next(sb for sb in at.selectbox if sb.label == "Why this score?")
    assert explain.options == ["Candidate C0001 — 100"]
    assert not any("anna@example.com" in m.value or "Анна" in m.value for m in at.markdown)
