import pytest

from talentlens.cv_parser import experience_from_dates, find_name, find_phone, parse_cv, parse_cv_file
from talentlens.text_extract import UnreadableFile, extract_text

from conftest import TODAY


def test_russian_docx(vocab, fixture_bytes):
    cv, text = parse_cv_file("anna_petrova.docx", fixture_bytes("anna_petrova.docx"), vocab, TODAY)
    assert cv.name == "Анна Петрова"
    assert cv.position == "Аналитик данных"
    assert cv.experience == pytest.approx(4.5, abs=0.1)
    assert {"Python", "SQL", "Excel"} <= set(cv.skills)
    assert ("English", "B2") in cv.languages
    assert ("Russian", "Native") in cv.languages
    assert "Анна" in text


def test_english_pdf(vocab, fixture_bytes):
    cv, _ = parse_cv_file("james_carter.pdf", fixture_bytes("james_carter.pdf"), vocab, TODAY)
    assert cv.name == "James Carter"
    assert cv.email.endswith("@example.com")
    assert cv.phone.startswith("+44")
    assert cv.experience > 5
    assert "experience_from_dates" in cv.notes


def test_plain_text(vocab, fixture_bytes):
    cv, _ = parse_cv_file("li_wei.txt", fixture_bytes("li_wei.txt"), vocab, TODAY)
    assert cv.name == "Li Wei"
    assert ("English", "C1") in cv.languages
    assert ("Chinese", "Native") in cv.languages


SPANISH = """María López García
Analista de datos
Correo: maria.lopez@example.com · Tel: +34 612 345 678

Experiencia
Analista de datos, Banco Sol — 03/2019 – actualidad

Habilidades
SQL, Python, Excel avanzado, Power BI

Idiomas
Español: nativo; Inglés: B2
"""

CHINESE = """姓名：王芳
求职意向：数据分析师
电话：+86 138 0013 8000
工作经历
2018年3月 - 至今  某某科技公司 数据分析师
技能：Python、SQL、Excel
语言：英语 C1，中文 母语
"""


def test_spanish_cv(vocab):
    cv = parse_cv(SPANISH, "cv.txt", vocab, TODAY)
    assert cv.name == "María López García"
    assert cv.position == "Analista de datos"
    assert cv.email == "maria.lopez@example.com"
    assert cv.experience == pytest.approx(7.8, abs=0.2)
    assert {"SQL", "Python", "Excel", "Power BI"} <= set(cv.skills)
    assert ("Spanish", "Native") in cv.languages and ("English", "B2") in cv.languages


def test_chinese_cv(vocab):
    cv = parse_cv(CHINESE, "cv.txt", vocab, TODAY)
    assert cv.name == "王芳"
    assert cv.position == "数据分析师"
    assert cv.experience == pytest.approx(8.8, abs=0.2)
    assert {"Python", "SQL", "Excel"} <= set(cv.skills)
    assert ("English", "C1") in cv.languages


def test_name_from_file_when_text_has_none(vocab):
    cv = parse_cv("Skills: SQL\n", "Ivan_Petrov_CV.pdf", vocab, TODAY)
    assert cv.name == "Ivan Petrov"
    assert "name_from_file" in cv.notes
    assert "no_contacts" in cv.notes


def test_overlapping_jobs_are_not_counted_twice():
    text = "Job A 01/2020 - 12/2021\nJob B 06/2021 - 12/2022"
    assert experience_from_dates(text, TODAY) == pytest.approx(3.0, abs=0.1)


def test_dates_are_not_phones():
    assert find_phone("Worked 2015 - 2019 and 2019 - 2023") == ""
    assert find_phone("Phone: +1 (415) 555-0100") == "+1 (415) 555-0100"


def test_age_and_gender_are_not_extracted(vocab):
    cv = parse_cv("John Smith\nAge: 45\nGender: male\nSkills: SQL", "x.txt", vocab, TODAY)
    row = cv.as_row()
    assert "45" not in str(row) and "male" not in str(row).lower()


def test_unreadable_files():
    for name, content in [("cv.doc", b"\xd0\xcf\x11\xe0 cut-off word file"), ("cv.pdf", b"not a pdf"),
                          ("cv.odt", b"not a zip"), ("cv.docx", b"PK\x03\x04 broken")]:
        with pytest.raises(UnreadableFile) as error:
            extract_text(name, content)
        assert error.value.code == "broken", name
    with pytest.raises(UnreadableFile) as other:
        extract_text("cv.pages", b"...")
    assert other.value.code == "unsupported"
    with pytest.raises(UnreadableFile) as empty:
        extract_text("cv.html", b"<html><body>  </body></html>")
    assert empty.value.code == "no_text"


def test_doc_that_is_really_docx_or_rtf(fixture_bytes):
    """Files are often renamed: a .doc may hold a DOCX or RTF document."""
    assert "Анна Петрова" in extract_text("cv.doc", fixture_bytes("anna_petrova.docx"))
    assert "Ann Lee" in extract_text("cv.doc", b"{\\rtf1\\ansi Ann Lee\\par Excel}")


def test_text_encodings():
    assert extract_text("a.txt", "Иван Петров".encode("cp1251")) == "Иван Петров"
    assert extract_text("a.txt", "﻿José".encode("utf-8")) == "José"


@pytest.mark.parametrize("line, name", [
    ("Michael O'Brien", "Michael O'Brien"),
    ("Ronald McDonald", "Ronald McDonald"),
    ("Anna van der Berg", "Anna van der Berg"),
    ("Jean-Luc Picard", "Jean-Luc Picard"),
    ("KARIMOV AZIZ BAXTIYOR O'G'LI", "Karimov Aziz Baxtiyor O'g'li"),
    ("ТОШМАТОВ АЗИЗ", "Тошматов Азиз"),
])
def test_names_in_many_forms(line, name, vocab):
    assert find_name(f"{line}\nAccountant\n", "cv.pdf", vocab) == (name, True)


@pytest.mark.parametrize("line", ["Data Analysis", "Project Management", "Top Skills", "Persönliche Daten",
                                  "MA'LUMOTNOMA", "English Russian"])
def test_headings_and_skills_are_not_names(line, vocab):
    name, found = find_name(f"{line}\n", "cv_anna_lee.pdf", vocab)
    assert not found and name == "Anna Lee"


@pytest.mark.parametrize("text, years", [
    ("seit 04/2021", 5.8),
    ("Depuis janvier 2022 — Talentis", 5.0),
    ("desde marzo de 2023", 3.8),
    ("2019 y. sentabr - h.v.", 7.3),
    ("2017 ж. қыркүйек – 2021 ж. мамыр", 3.8),
    ("2010-2013 йй.", 3.0),
    ("since 2019 to 2021", 2.0),
    ("iyul 2020 - iyun 2021", 1.0),
])
def test_local_date_styles(text, years):
    assert experience_from_dates(text, TODAY) == years


@pytest.mark.parametrize("line, phone", [
    ("Tel: (90) 123-45-67", "(90) 123-45-67"),
    ("Тел.: 90 123 45 67", "90 123 45 67"),
    ("+998 91 555 44 33", "+998 91 555 44 33"),
    ("INN 305123456", ""),
    ("2015 - 2019", ""),
])
def test_local_phone_numbers(line, phone):
    assert find_phone(line) == phone


def test_nationality_is_not_a_language(vocab):
    cv = parse_cv("Anna Lee\nNationality: Russian\nSkills: SQL\n", "cv.txt", vocab, today=TODAY)
    assert cv.languages == []
    cv = parse_cv("Anna Lee\nNationality: Russian\nLanguages: English (B2)\n", "cv.txt", vocab, today=TODAY)
    assert cv.languages == [("English", "B2")]
