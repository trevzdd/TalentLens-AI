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


@pytest.mark.parametrize("text, title, years, must, nice, languages", [
    ("Вакансия: Башкы бухгалтер\nТалаптар:\n- кеминде 3 жыл тажрыйба\n- 1C, Excel, салык эсеби\n"
     "- орус тили (эркин)\nАртыкчылык:\n- англис тили",
     "Башкы бухгалтер", 3.0, {"Excel", "1C", "Taxation"}, set(), [("Russian", "C1")]),
    ("Ҷои холӣ: Барномасоз\nТалабот:\n- на камтар аз 2 сол таҷриба\n- Python, SQL\n- забони русӣ\n"
     "Бартарӣ дорад: Docker",
     "Барномасоз", 2.0, {"Python", "SQL"}, {"Docker"}, [("Russian", None)]),
    ("Vəzifə: HR mütəxəssisi\nTələblər:\n- ən azı 3 il iş təcrübəsi\n- işə qəbul, əmək qanunvericiliyi\n"
     "- rus dili (B2)\nÜstünlükdür: ingilis dili, danışıqlar",
     "HR mütəxəssisi", 3.0, {"Recruitment", "Labour Law"}, {"Negotiation"}, [("Russian", "B2")]),
    ("Wezipe: Inžener\nTalaplar:\n- azyndan 5 ýyl iş tejribesi\n- AutoCAD, MS Excel\n- rus dili\n"
     "Artykmaçlyk: iňlis dili",
     "Inžener", 5.0, {"Excel", "AutoCAD"}, set(), [("Russian", None)]),
    ("عنوان شغلی: کارشناس منابع انسانی\nشرایط احراز:\n- حداقل ۳ سال سابقه کار\n"
     "- جذب و استخدام، قانون کار، اکسل\n- زبان انگلیسی (B2)\nمزیت: مذاکره",
     "کارشناس منابع انسانی", 3.0, {"Excel", "Recruitment", "Labour Law"}, {"Negotiation"},
     [("English", "B2")]),
    ("Vị trí: Chuyên viên phân tích dữ liệu\nYêu cầu:\n- Ít nhất 2 năm kinh nghiệm\n"
     "- Python, SQL, Power BI\n- Tiếng Anh (B2)\nƯu tiên: Tableau",
     "Chuyên viên phân tích dữ liệu", 2.0, {"Python", "SQL", "Power BI", "Data Analysis"},
     {"Tableau"}, [("English", "B2")]),
    ("Functie: Accountmanager\nFunctie-eisen:\n- minimaal 3 jaar werkervaring in verkoop\n"
     "- CRM, Salesforce\n- Engels (C1)\nPré: Duits",
     "Accountmanager", 3.0, {"Sales", "CRM", "Salesforce"}, set(), [("English", "C1")]),
    ("תפקיד: מפתח/ת Python\nדרישות:\n- לפחות 3 שנות ניסיון\n- Python, Django, SQL\n"
     "- אנגלית ברמה גבוהה\nיתרון: Docker",
     "מפתח/ת Python", 3.0, {"Python", "SQL", "Django"}, {"Docker"}, [("English", "C1")]),
], ids=["ky", "tg", "az", "tk", "fa", "vi", "nl", "he"])
def test_more_regional_vacancies(text, title, years, must, nice, languages, vocab):
    job = parse_job(text, vocab)
    assert job.title == title
    assert job.min_experience == years
    assert set(job.must_skills) == must
    assert set(job.nice_skills) == nice
    assert sorted(job.languages) == sorted(languages)


@pytest.mark.parametrize("text, title, years, must, nice, languages", [
    ("عہدہ: اکاؤنٹنٹ\nضروریات:\n- کم از کم 3 سال کا تجربہ\n- Excel, QuickBooks\n- انگریزی (B2)\n"
     "ترجیح: SAP",
     "اکاؤنٹنٹ", 3.0, {"Excel", "QuickBooks"}, {"SAP"}, [("English", "B2")]),
    ("পদের নাম: ডেটা অ্যানালিস্ট\nযোগ্যতা:\n- কমপক্ষে ২ বছরের অভিজ্ঞতা\n- Python, SQL\n- ইংরেজি (B2)\n"
     "অগ্রাধিকার: Tableau",
     "ডেটা অ্যানালিস্ট", 2.0, {"Python", "SQL"}, {"Tableau"}, [("English", "B2")]),
    ("ตำแหน่ง: นักพัฒนา Python\nคุณสมบัติ:\n- ประสบการณ์อย่างน้อย 3 ปี\n- Python, Django, SQL\n"
     "- ภาษาอังกฤษ (B2)\nหากมีความรู้ Docker จะพิจารณาเป็นพิเศษ",
     "นักพัฒนา Python", 3.0, {"Python", "Django", "SQL"}, {"Docker"}, [("English", "B2")]),
    ("Post: Contabil\nCerințe:\n- minim 3 ani de experiență\n- Excel, SAP\n- limba engleză (B2)\n"
     "Constituie avantaj: Power BI",
     "Contabil", 3.0, {"Excel", "SAP"}, {"Power BI"}, [("English", "B2")]),
    ("Θέση: Λογιστής\nΑπαιτήσεις:\n- τουλάχιστον 3 χρόνια εμπειρία\n- Excel, SAP\n- Αγγλικά (B2)\n"
     "Επιθυμητά: Power BI",
     "Λογιστής", 3.0, {"Excel", "SAP"}, {"Power BI"}, [("English", "B2")]),
    ("Pozice: Účetní\nPožadavky:\n- minimálně 3 roky praxe\n- Excel, SAP\n- angličtina (B2)\n"
     "Výhodou: Power BI",
     "Účetní", 3.0, {"Excel", "SAP"}, {"Power BI"}, [("English", "B2")]),
    ("პოზიცია: ბუღალტერი\nმოთხოვნები:\n- მინიმუმ 3 წლიანი გამოცდილება\n- Excel, SAP\n"
     "- ინგლისური ენა (B2)\nუპირატესობა: Power BI",
     "ბუღალტერი", 3.0, {"Excel", "SAP"}, {"Power BI"}, [("English", "B2")]),
    ("Պաշտոն՝ Հաշվապահ\nՊահանջներ՝\n- առնվազն 3 տարվա փորձ\n- Excel, SAP\n- անգլերեն (B2)\n"
     "Ցանկալի է՝ Power BI",
     "Հաշվապահ", 3.0, {"Excel", "SAP"}, {"Power BI"}, [("English", "B2")]),
], ids=["ur", "bn", "th", "ro", "el", "cs", "ka", "hy"])
def test_vacancies_in_eight_more_languages(text, title, years, must, nice, languages, vocab):
    job = parse_job(text, vocab)
    assert job.title == title
    assert job.min_experience == years
    assert set(job.must_skills) == must
    assert set(job.nice_skills) == nice
    assert sorted(job.languages) == sorted(languages)


@pytest.mark.parametrize("text", [
    "тажрыйбасыз", "бе таҷриба", "təcrübəsiz", "tejribesiz", "بدون سابقه",
    "Không cần kinh nghiệm", "Geen ervaring vereist", "ללא ניסיון",
    "تجربہ ضروری نہیں", "অভিজ্ঞতার প্রয়োজন নেই", "ไม่จำเป็นต้องมีประสบการณ์", "Fără experiență",
    "Δεν απαιτείται εμπειρία", "Bez praxe", "გამოცდილების გარეშე", "Առանց փորձի",
])
def test_no_experience_in_more_languages(text):
    assert find_min_experience(text) == 0
