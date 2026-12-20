import pytest

from talentlens.job_parser import find_min_experience, parse_job


def test_english_vacancy(vocab):
    job = parse_job(
        "Data Analyst\n\nRequirements:\n- 3+ years of experience in data analysis\n- SQL, Python, Excel\n"
        "- English B2 or higher\n\nNice to have:\n- Tableau, Power BI",
        vocab,
    )
    assert job.title == "Data Analyst"
    assert {"SQL", "Python", "Excel"} <= set(job.must_skills)
    assert {"Tableau", "Power BI"} <= set(job.nice_skills)
    assert not set(job.must_skills) & set(job.nice_skills)
    assert job.languages == [("English", "B2")]
    assert job.min_experience == 3


def test_russian_vacancy(vocab):
    job = parse_job(
        "Вакансия: HR-менеджер\nТребования:\n- опыт работы от 2 лет\n- подбор персонала, кадровое делопроизводство\n"
        "- английский язык не ниже B1\nБудет плюсом:\n- знание 1С",
        vocab,
    )
    assert job.title == "HR-менеджер"
    assert "Recruitment" in job.must_skills
    assert "1C" in job.nice_skills
    assert job.languages == [("English", "B1")]
    assert job.min_experience == 2


def test_spanish_and_chinese_vacancies(vocab):
    es = parse_job("Analista de datos\nRequisitos: SQL, Python. Experiencia mínima de 4 años. Inglés avanzado.", vocab)
    assert {"SQL", "Python"} <= set(es.must_skills) and es.min_experience == 4
    assert ("English", "C1") in es.languages
    zh = parse_job("职位：数据分析师\n任职要求：3年以上工作经验，熟练使用SQL和Python，英语六级", vocab)
    assert zh.title == "数据分析师" and zh.min_experience == 3
    assert {"SQL", "Python"} <= set(zh.must_skills)


@pytest.mark.parametrize(
    "text, years",
    [
        ("at least 5 years of experience", 5),
        ("опыт от 3 лет", 3),
        ("mindestens 2 Jahre Berufserfahrung", 2),
        ("No experience required", 0),
        ("1-3 years of experience", 1),
    ],
)
def test_min_experience(text, years):
    assert (find_min_experience(text) or 0) == years


def test_notes_when_nothing_found(vocab):
    job = parse_job("We are a friendly team.", vocab)
    assert set(job.notes) == {"no_skills", "no_experience", "no_languages"}


@pytest.mark.parametrize("text, title, years, languages", [
    ("Vakansiya: Kadrlar bo'limi mutaxassisi\nTalablar:\n- Kamida 3 yillik ish tajribasi\n"
     "- Rus tilini erkin bilish\nAfzallik:\n- ingliz tili",
     "Kadrlar bo'limi mutaxassisi", 3.0, [("Russian", "C1")]),
    ("Вакансия: Бош бухгалтер\nТалаблар:\n- Камида 5 йиллик иш тажрибаси\n- Рус тили (эркин)\n"
     "Афзаллик: инглиз тили",
     "Бош бухгалтер", 5.0, [("Russian", "C1")]),
    ("Бос орын: HR-менеджер\nТалаптар:\n- Кемінде 2 жыл жұмыс тәжірибесі\n"
     "- Қазақ және орыс тілдерін еркін меңгеру\nАртықшылық: ағылшын тілі B1",
     "HR-менеджер", 2.0, [("Russian", "C1"), ("Kazakh", "C1")]),
    ("İK Uzmanı\nAranan nitelikler:\n- En az 3 yıl deneyim\n- İyi derecede İngilizce",
     "İK Uzmanı", 3.0, [("English", "B2")]),
])
def test_regional_vacancies(text, title, years, languages, vocab):
    job = parse_job(text, vocab)
    assert job.title == title
    assert job.min_experience == years
    assert sorted(job.languages) == sorted(languages)  # nice-to-have languages are not required
