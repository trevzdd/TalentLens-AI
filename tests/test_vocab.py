import pytest

from talentlens.vocab import (
    LEVELS, Vocabulary, display_language, find_level, format_languages, level_rank, split_list,
)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("English (B2), German - A2", [("English", "B2"), ("German", "A2")]),
        ("Английский — свободно, немецкий А2", [("English", "C1"), ("German", "A2")]),
        ("Inglés: nivel avanzado; Español nativo", [("English", "C1"), ("Spanish", "Native")]),
        ("Ағылшын тілі B1", [("English", "B1")]),
        ("Ingliz tili — B2", [("English", "B2")]),
        ("Bahasa Inggris (B2)", [("English", "B2")]),
        ("İngilizce: ileri seviye", [("English", "C1")]),
        ("英语 C1，日语 N/A", [("English", "C1"), ("Japanese", None)]),
        ("اللغة الإنجليزية B2", [("English", "B2")]),
    ],
)
def test_languages_in_many_languages(vocab, text, expected):
    found = vocab.find_languages(text)
    for item in expected:
        assert item in found, (text, found)


def test_country_names_are_not_languages(vocab):
    assert vocab.find_languages("Worked in Indonesia and Rusia") == []


@pytest.mark.parametrize(
    "text, skill",
    [
        ("Advanced MS Excel and SQL", "Excel"),
        ("Python 3, pandas", "Python"),
        ("Experiencia con Excel avanzado", "Excel"),
        ("精通 Python 和 SQL", "SQL"),
        ("Personalbeschaffung und Arbeitsrecht", "Recruitment"),
        ("Node.js, C++, C#", "C++"),
    ],
)
def test_skills_with_synonyms(vocab, text, skill):
    assert skill in vocab.find_skills(text)


def test_skill_words_inside_other_words_do_not_count(vocab):
    assert "R" not in vocab.find_skills("Recruitment and Rust")
    assert "Go" not in vocab.find_skills("Good communication, going forward")


def test_custom_skills():
    v = Vocabulary({"Forklift": ["погрузчик", "montacargas"]})
    assert "Forklift" in v.find_skills("Опыт работы на погрузчике 5 лет")
    assert v.canonical_skill("montacargas") == "Forklift"
    assert "Forklift" in v.skill_names


def test_parse_and_format_round_trip(vocab):
    items = vocab.parse_languages("English (B2), русский (родной), Deutsch")
    assert items == [("English", "B2"), ("Russian", "Native"), ("German", None)]
    assert vocab.parse_languages(format_languages(items)) == items
    assert vocab.parse_skills("ms excel, Python ,python") == ["Excel", "Python"]
    assert split_list("a, b; c\nd") == ["a", "b", "c", "d"]


def test_levels():
    assert find_level("B2+") == "B2"
    assert find_level("Upper-Intermediate") == "B2"
    assert find_level("родной") == "Native"
    assert find_level("С1") == "C1"  # Cyrillic С
    assert level_rank("Native") > level_rank("C2") > level_rank("A1") > level_rank(None)
    assert LEVELS[0] == "A1"


def test_language_names_shown_in_interface_language():
    assert display_language("English", "ru").casefold() == "английский"
    assert display_language("English", "es").casefold() == "inglés"
    assert display_language("English", "zh") == "英语"
    assert display_language("Klingon", "ru") == "Klingon"


def test_custom_skill_word_endings_but_not_short_words():
    v = Vocabulary({"Forklift": ["погрузчик"], "QA": []})
    assert "Forklift" in v.find_skills("работал на погрузчиках")
    assert "QA" in v.find_skills("QA engineer")
    assert "QA" not in v.find_skills("Qatar")  # short words must match exactly


def test_patterns_have_no_yo():
    """Texts are compared with ё written as е, so a pattern with ё would never match."""
    from talentlens import vocab as v

    patterns = [p for _, words in v._LEVEL_WORDS for p in words]
    patterns += [p for words in [*v.SKILLS.values(), *v.SKILL_SYNONYMS.values()] for p in words]
    assert not [p for p in patterns if "ё" in p.replace("[её]", "").replace("[ёе]", "")]


def test_linkedin_and_regional_levels(vocab):
    found = dict(vocab.find_languages(
        "English (Full Professional), French (Professional Working), Spanish (Limited Working), "
        "German (Elementary), Italian (Native or Bilingual)"
    ))
    assert found == {"English": "C1", "French": "B2", "Spanish": "B1", "German": "A2", "Italian": "Native"}
    assert dict(vocab.find_languages("рус тили (эркин), инглиз тили (луғат ёрдамида)")) == {
        "Russian": "C1", "English": "A2"}
    assert dict(vocab.find_languages("ingliz tili: yaxshi; nemis tili: boshlang'ich")) == {
        "English": "B1", "German": "A1"}
