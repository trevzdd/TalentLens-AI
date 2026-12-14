from datetime import date
from io import StringIO
from pathlib import Path

import pytest

from data import load_candidates
from matching import rank_candidates
from resume_parser import (
    experience_from_dates,
    extract_text,
    find_name,
    parse_files,
    parse_resume,
)

TODAY = date(2026, 12, 14)
SAMPLES = Path(__file__).parent.parent / "sample_cvs"


def sample_files():
    return [(p.name, p.read_bytes()) for p in sorted(SAMPLES.iterdir())]


def test_sample_cvs_are_parsed():
    table, problems = parse_files(sample_files(), TODAY)
    assert problems == []
    rows = table.set_index("File")

    anna = rows.loc["anna_petrova.docx"]
    assert anna["Name"] == "Анна Петрова"
    assert anna["Experience"] == 4.5  # stated: 4 years 6 months
    assert {"Python", "SQL", "Power BI", "Data Analysis", "Excel"} <= set(anna["Skills"].split(", "))
    assert anna["Languages"] == "English, Russian, German"  # read from a Word table

    james = rows.loc["james_carter.pdf"]
    assert james["Name"] == "James Carter"
    assert james["Experience"] == pytest.approx(9.8, abs=0.1)  # Jan 2017 to now, study years ignored
    assert "Recruitment" in james["Skills"] and "HR Analytics" in james["Skills"]
    assert james["Languages"] == "English, Spanish"

    li = rows.loc["li_wei.txt"]
    assert li["Experience"] == 6
    assert li["Languages"] == "English, Chinese"


def test_parsed_cvs_feed_matching():
    table, _ = parse_files(sample_files(), TODAY)
    candidates, warnings = load_candidates(StringIO(table.to_csv(index=False)))
    assert warnings == []
    ranked = rank_candidates(candidates, ["Python", "SQL"], ["English"], 2)
    assert ranked.loc[0, "Candidate"] == "Анна Петрова"
    assert ranked.loc[0, "Match score (%)"] == 100


def test_aliases_become_one_skill_name():
    row = parse_resume("Jane Doe\nSkills: MS Excel, python3, PostgreSQL", "x.txt", TODAY)
    assert row["Skills"] == "Python, SQL, Excel"


def test_skill_is_not_found_inside_another_word():
    row = parse_resume("Jane Doe\nJavaScript developer", "x.txt", TODAY)
    assert row["Skills"] == "JavaScript"  # not Java as well


def test_languages_prefer_languages_section():
    text = "Jane Doe\nWorked at a German bank\nLanguages\nEnglish, French"
    assert parse_resume(text, "x.txt", TODAY)["Languages"] == "English, French"


@pytest.mark.parametrize(
    "text, years",
    [
        ("Total experience: 5 years", 5),
        ("7+ years of professional experience", 7),
        ("Опыт работы — 3 года", 3),
        ("Опыт работы: 6 лет 6 месяцев", 6.5),
    ],
)
def test_stated_experience(text, years):
    assert parse_resume("Jane Doe\n" + text, "x.txt", TODAY)["Experience"] == years


def test_overlapping_jobs_are_counted_once():
    assert experience_from_dates("2018 – 2022\n2020 – 2021", TODAY) == 4


def test_experience_dates_in_russian():
    assert experience_from_dates("март 2024 — по настоящее время", TODAY) == pytest.approx(2.8, abs=0.1)


def test_missing_experience_is_flagged():
    row = parse_resume("Jane Doe\nSkills: SQL", "x.txt", TODAY)
    assert row["Experience"] == 0
    assert "experience not found" in row["Notes"]


def test_name_falls_back_to_file_name():
    name, found = find_name("python sql excel", "resume_john_smith.pdf")
    assert (name, found) == ("John Smith", False)


def test_unreadable_files_are_reported_not_fatal():
    table, problems = parse_files(
        [("old.doc", b"x"), ("empty.txt", b"   "), ("broken.pdf", b"not a pdf")], TODAY
    )
    assert table.empty and list(table.columns)[:2] == ["ID", "Name"]
    assert len(problems) == 3
    assert ".docx" in problems[0] and "scanned" in problems[1]


def test_txt_in_windows_1251():
    assert "Иван Иванов" in extract_text("cv.txt", "Иван Иванов".encode("cp1251"))
