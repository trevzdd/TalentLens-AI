from job_parser import parse_job

ENGLISH = """Data Analyst
Requirements:
- 2+ years of experience in data analysis
- Strong SQL and Python, MS Excel
- English B2 or higher
Nice to have:
- Power BI or Tableau
We offer:
- Remote work, Excel training budget
"""

RUSSIAN = """Вакансия: Аналитик данных
Требуемый опыт работы: 1–3 года
Требования:
• уверенное знание SQL, Python
• английский язык не ниже B1
• знание Power BI будет плюсом
"""


def test_english_job_description():
    job = parse_job(ENGLISH)
    assert job["title"] == "Data Analyst"
    assert job["must_skills"] == ["Python", "SQL", "Excel", "Data Analysis"]
    assert job["nice_skills"] == ["Power BI", "Tableau"]
    assert job["languages"] == ["English"]
    assert job["min_experience"] == 2
    assert job["notes"] == []


def test_russian_job_description():
    job = parse_job(RUSSIAN)
    assert job["title"] == "Аналитик данных"
    assert job["must_skills"] == ["Python", "SQL"]
    assert job["nice_skills"] == ["Power BI"]  # "будет плюсом" on the same line
    assert job["languages"] == ["English"]
    assert job["min_experience"] == 1  # lower end of "1–3 года"


def test_single_plus_line_does_not_make_the_rest_optional():
    job = parse_job("Recruiter\nTableau is a plus\nMust know Excel")
    assert job["nice_skills"] == ["Tableau"]
    assert job["must_skills"] == ["Excel"]


def test_no_experience_and_unknown_skills_are_reported():
    job = parse_job("Courier\nNo experience required\nDriving licence")
    assert job["min_experience"] == 0
    assert job["must_skills"] == []
    assert any("no known skills" in n for n in job["notes"])
