"""Realistic CVs of fictional people, in the layouts HR actually receives.

Each entry: the CV as blocks (paragraphs and tables, in page order), the file
type to build it as, and what must be read from it. All people, companies,
phone numbers and e-mails are made up.
"""
from __future__ import annotations

from io import BytesIO

P, T, H = "p", "table", "header"  # paragraph, table (list of rows), page header

CORPUS = [
    {
        "id": "uz_latin_malumotnoma",
        "file": "karimova_malumotnoma.docx",
        "blocks": [
            (P, "MA'LUMOTNOMA"),
            (P, "KARIMOVA DILNOZA RUSTAMOVNA"),
            (P, '2019 yil 1 sentabrdan: "Agrobank" ATB Toshkent filiali, kadrlar bo\'limi bosh mutaxassisi'),
            (T, [
                ["Tug'ilgan yili:", "12.03.1992", "Tug'ilgan joyi:", "Toshkent shahri"],
                ["Millati:", "o'zbek", "Partiyaviyligi:", "yo'q"],
                ["Ma'lumoti:", "oliy", "Tamomlagan:", "2014 yil, Toshkent davlat iqtisodiyot universiteti"],
                ["Ma'lumoti bo'yicha mutaxassisligi:", "Inson resurslarini boshqarish"],
                ["Qaysi chet tillarini biladi:", "rus tili (erkin), ingliz tili (o'rta)"],
                ["Tel:", "(90) 123-45-67"],
                ["E-mail:", "d.karimova@example.uz"],
            ]),
            (P, "MEHNAT FAOLIYATI"),
            (P, '2014-2016 yy. - "Uzbektelecom" AK, kadrlar bo\'limi mutaxassisi'),
            (P, '2016-2019 yy. - "Hamkorbank" ATB, xodimlarni tanlash bo\'yicha yetakchi mutaxassis'),
            (P, '2019 y. sentabr - h.v. - "Agrobank" ATB, kadrlar bo\'limi bosh mutaxassisi'),
            (P, "Ko'nikmalar: xodimlarni tanlash, ish haqi hisoblash, 1C, MS Excel, mehnat qonunchiligi"),
        ],
        "expect": {
            "name": "Karimova Dilnoza Rustamovna",
            "email": "d.karimova@example.uz",
            "phone": "(90) 123-45-67",
            "experience": 12.3,
            "skills": {"Recruitment", "Payroll", "1C", "Excel", "Labour Law"},
            "languages": {("Russian", "C1"), ("English", "B1")},
        },
    },
    {
        "id": "uz_cyrillic_malumotnoma",
        "file": "toshmatov_malumotnoma.docx",
        "blocks": [
            (P, "МАЪЛУМОТНОМА"),
            (P, "ТОШМАТОВ АЗИЗ БАХТИЁРОВИЧ"),
            (T, [
                ["Туғилган йили:", "1988", "Туғилган жойи:", "Самарқанд вилояти"],
                ["Миллати:", "ўзбек", "Маълумоти:", "олий"],
                ["Мутахассислиги:", "Бухгалтерия ҳисоби ва аудит"],
                ["Қайси чет тилларини билади:", "рус тили (эркин), инглиз тили (луғат ёрдамида)"],
                ["Тел.:", "+998 91 555 44 33"],
            ]),
            (P, "МЕҲНАТ ФАОЛИЯТИ"),
            (P, '2010-2013 йй. - "Самарқанд Нон" МЧЖ, бухгалтер'),
            (P, '2013-2020 йй. - "Ипак Йўли" банки, бош бухгалтер ўринбосари'),
            (P, '2020 й. март - ҳ.в. - "Silk Road Trade" МЧЖ, бош бухгалтер'),
            (P, "Кўникмалар: 1С: Бухгалтерия, МСФО, солиқ ҳисоботи, бухгалтерия ҳисоби, Excel"),
        ],
        "expect": {
            "name": "Тошматов Азиз Бахтиёрович",
            "phone": "+998 91 555 44 33",
            "experience": 16.8,
            "skills": {"1C", "IFRS", "Taxation", "Accounting", "Excel"},
            "languages": {("Russian", "C1"), ("English", "A2")},
        },
    },
    {
        "id": "kazakh",
        "file": "seitkali_tuyindeme.docx",
        "blocks": [
            (P, "ТҮЙІНДЕМЕ"),
            (P, "Аты-жөні: Сейтқали Айгерім Бауыржанқызы"),
            (P, "Лауазым: HR-менеджер"),
            (P, "Телефон: +7 701 234 5678"),
            (P, "Email: aigerim.s@example.kz"),
            (P, "Жұмыс тәжірибесі"),
            (T, [
                ["2017 ж. қыркүйек – 2021 ж. мамыр", "«Қазпошта» АҚ, кадр маманы"],
                ["2021 ж. маусым – қазіргі уақытқа дейін", "«Kaspi Bank» АҚ, HR-менеджер"],
            ]),
            (P, "Білімі"),
            (P, "2013–2017: Әл-Фараби атындағы ҚазҰУ, психология"),
            (P, "Тілдер"),
            (P, "Қазақ тілі – ана тілі"),
            (P, "Орыс тілі – еркін"),
            (P, "Ағылшын тілі – B2"),
            (P, "Дағдылар"),
            (P, "Персоналды іріктеу, жалақы есептеу, 1С, Excel, еңбек құқығы"),
        ],
        "expect": {
            "name": "Сейтқали Айгерім Бауыржанқызы",
            "position": "HR-менеджер",
            "email": "aigerim.s@example.kz",
            "phone": "+7 701 234 5678",
            "experience": 9.3,
            "skills": {"Recruitment", "Payroll", "1C", "Excel", "Labour Law"},
            "languages": {("Kazakh", "Native"), ("Russian", "C1"), ("English", "B2")},
        },
    },
    {
        "id": "german_lebenslauf_tables",
        "file": "lebenslauf_schneider.docx",
        "blocks": [
            (P, "Lebenslauf"),
            (P, "Persönliche Daten"),
            (T, [
                ["Name:", "Lena Schneider"],
                ["Geburtsdatum:", "14.05.1990"],
                ["Anschrift:", "Musterstraße 12, 20095 Hamburg"],
                ["Telefon:", "+49 170 1234567"],
                ["E-Mail:", "lena.schneider@example.de"],
            ]),
            (P, "Berufserfahrung"),
            (T, [
                ["seit 04/2021", "Senior Data Analyst, Muster GmbH, Berlin"],
                ["03/2017 – 03/2021", "Data Analyst, Beispiel AG, Hamburg"],
            ]),
            (P, "Ausbildung"),
            (T, [["10/2011 – 02/2017", "M.Sc. Statistik, Universität Hamburg"]]),
            (P, "Sprachkenntnisse"),
            (T, [["Deutsch", "Muttersprache"], ["Englisch", "verhandlungssicher"], ["Französisch", "Grundkenntnisse"]]),
            (P, "IT-Kenntnisse"),
            (P, "Python, SQL, Tableau, Power BI, Statistik"),
        ],
        "expect": {
            "name": "Lena Schneider",
            "email": "lena.schneider@example.de",
            "phone": "+49 170 1234567",
            "experience": 9.8,
            "skills": {"Python", "SQL", "Tableau", "Power BI", "Statistics"},
            "languages": {("German", "Native"), ("English", "C1"), ("French", "A1")},
        },
    },
    {
        "id": "english_header_contacts",
        "file": "cv_final_v3.docx",
        "blocks": [
            (H, "Michael O'Brien  |  +44 7700 900123  |  michael.obrien@example.co.uk"),
            (P, "Michael O'Brien"),
            (P, "Talent Acquisition Partner"),
            (P, "Profile"),
            (P, "Recruiter with a background in tech hiring, employer branding and onboarding."),
            (P, "Experience"),
            (P, "Talent Acquisition Partner, Northwind Ltd — Jan 2021 – Present"),
            (P, "Recruitment Consultant, Contoso Recruitment — Jul 2017 – Dec 2020"),
            (P, "Education"),
            (P, "BA Psychology, University of Leeds, 2014 – 2017"),
            (P, "Skills: Recruitment, Interviewing, Employer Branding, Onboarding, LinkedIn Recruiter, Excel"),
            (P, "Languages: English (native), Spanish (conversational)"),
        ],
        "expect": {
            "name": "Michael O'Brien",
            "position": "Talent Acquisition Partner",
            "email": "michael.obrien@example.co.uk",
            "phone": "+44 7700 900123",
            "experience": 9.5,
            "skills": {"Recruitment", "Interviewing", "Employer Branding", "Onboarding", "Excel"},
            "languages": {("English", "Native"), ("Spanish", "B1")},
        },
    },
    {
        "id": "turkish",
        "file": "elif_yilmaz_ozgecmis.docx",
        "blocks": [
            (P, "ÖZGEÇMİŞ"),
            (P, "Ad Soyad: Elif Yılmaz"),
            (P, "Pozisyon: İnsan Kaynakları Uzmanı"),
            (P, "Telefon: +90 532 123 45 67"),
            (P, "E-posta: elif.yilmaz@example.com.tr"),
            (P, "İŞ DENEYİMİ"),
            (P, "Mart 2018 - Halen | ABC Holding, İK Uzmanı"),
            (P, "Haziran 2015 - Şubat 2018 | XYZ A.Ş., İK Asistanı"),
            (P, "EĞİTİM"),
            (P, "2011 - 2015 | Marmara Üniversitesi, İşletme"),
            (P, "YABANCI DİL"),
            (P, "İngilizce - İleri seviye"),
            (P, "Almanca - Başlangıç"),
            (P, "BECERİLER"),
            (P, "İşe alım, bordro, MS Excel, SAP"),
        ],
        "expect": {
            "name": "Elif Yılmaz",
            "position": "İnsan Kaynakları Uzmanı",
            "email": "elif.yilmaz@example.com.tr",
            "phone": "+90 532 123 45 67",
            "experience": 11.6,
            "skills": {"Recruitment", "Payroll", "Excel", "SAP"},
            "languages": {("English", "C1"), ("German", "A1")},
        },
    },
    {
        "id": "arabic",
        "file": "ahmad_cv.docx",
        "blocks": [
            (P, "السيرة الذاتية"),
            (P, "الاسم: أحمد محمود الخطيب"),
            (P, "المسمى الوظيفي: محاسب"),
            (P, "الهاتف: +971 50 123 4567"),
            (P, "البريد الإلكتروني: ahmad.k@example.ae"),
            (P, "الخبرة العملية"),
            (P, "2016 - 2020: شركة الأمل للتجارة، محاسب"),
            (P, "2020 - حتى الآن: مجموعة النور، محاسب أول"),
            (P, "اللغات"),
            (P, "العربية: اللغة الأم"),
            (P, "الإنجليزية: جيد جداً"),
            (P, "المهارات"),
            (P, "المحاسبة، Excel، SAP، إعداد التقارير المالية"),
        ],
        "expect": {
            "name": "أحمد محمود الخطيب",
            "position": "محاسب",
            "email": "ahmad.k@example.ae",
            "phone": "+971 50 123 4567",
            "experience": 11.0,
            "skills": {"Accounting", "Excel", "SAP"},
            "languages": {("Arabic", "Native"), ("English", "B2")},
        },
    },
    {
        "id": "french",
        "file": "cv_camille_dubois.docx",
        "blocks": [
            (P, "CV"),
            (P, "Camille Dubois"),
            (P, "Chargée de recrutement"),
            (P, "camille.dubois@example.fr | 06 12 34 56 78"),
            (P, "EXPÉRIENCE PROFESSIONNELLE"),
            (P, "Depuis janvier 2022 — Talentis, Chargée de recrutement"),
            (P, "Sept. 2018 – déc. 2021 — RH Conseil, Assistante RH"),
            (P, "FORMATION"),
            (P, "2015 – 2018 : Licence RH, Université Lyon 2"),
            (P, "LANGUES"),
            (P, "Français : langue maternelle"),
            (P, "Anglais : courant (C1)"),
            (P, "Espagnol : notions"),
            (P, "COMPÉTENCES"),
            (P, "Recrutement, Sourcing, Excel, Droit du travail, Paie"),
        ],
        "expect": {
            "name": "Camille Dubois",
            "position": "Chargée de recrutement",
            "email": "camille.dubois@example.fr",
            "phone": "06 12 34 56 78",
            "experience": 8.3,
            "skills": {"Recruitment", "Excel", "Labour Law", "Payroll"},
            "languages": {("French", "Native"), ("English", "C1"), ("Spanish", "A1")},
        },
    },
    {
        "id": "russian_hh_pdf",
        "file": "Смирнов Алексей Викторович.pdf",
        "expect": {
            "name": "Смирнов Алексей Викторович",
            "position": "Руководитель отдела продаж",
            "email": "a.smirnov@example.ru",
            "phone": "+7 (916) 555-12-34",
            "experience": 10.4,
            "skills": {"Sales", "B2B Sales", "CRM", "Negotiation", "1C", "Team Management"},
            "languages": {("Russian", "Native"), ("English", "B1")},
        },
    },
    {
        "id": "linkedin_pdf",
        "file": "Profile.pdf",
        "expect": {
            "name": "Nodira Rakhimova",
            "email": "nodira.rakhimova@example.com",
            "experience": 7.8,
            "skills": {"SQL", "Python", "Power BI", "Data Analysis", "Excel"},
            "languages": {("English", "C1"), ("Russian", "Native"), ("Uzbek", "Native"), ("German", "A2")},
        },
    },
]


def build_docx(blocks) -> bytes:
    """A DOCX with the paragraphs, tables and page header in the given order."""
    import docx

    document = docx.Document()
    for kind, content in blocks:
        if kind == H:
            document.sections[0].header.paragraphs[0].text = content
        elif kind == P:
            document.add_paragraph(content)
        else:
            width = max(len(row) for row in content)
            table = document.add_table(rows=len(content), cols=width)
            for r, row in enumerate(content):
                for c, cell in enumerate(row):
                    table.cell(r, c).text = cell
    out = BytesIO()
    document.save(out)
    return out.getvalue()
