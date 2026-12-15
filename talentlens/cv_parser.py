"""Read a CV's text into candidate fields.

Rule-based: name, desired position, contacts, years of experience, skills
and languages with levels. Results can be wrong, so the app always shows
them to HR for checking before they are saved.

Age, gender, photo, marital status and similar details are deliberately
not extracted: they must not influence candidate selection.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from talentlens.text_extract import extract_text
from talentlens.vocab import Vocabulary, format_languages, normalise

# Section headings in the main languages. A heading is a line on its own.
SECTION_HEADINGS = {
    "experience": [
        r"(?:work |professional )?experience", r"employment(?: history)?", r"work history",
        r"опыт работы", r"опыт", r"трудовая деятельность", r"места работы", r"досвід роботи", r"досвід",
        r"жұмыс тәжірибесі", r"ish tajribasi", r"mehnat faoliyati",
        r"experiencia(?: laboral| profesional)?", r"exp[ée]rience(?:s)?(?: professionnelle(?:s)?)?",
        r"berufserfahrung", r"beruflicher werdegang", r"experi[êe]ncia(?: profissional)?",
        r"esperienz[ae](?: lavorativ[ae]| professional[ei])?", r"i[şs] deneyimi", r"deneyim",
        r"do[śs]wiadczenie(?: zawodowe)?", r"pengalaman(?: kerja)?", r"الخبرة(?: العملية| المهنية)?",
        r"कार्य अनुभव", r"अनुभव", "工作经历", "工作经验", "職歴", "職務経歴", "경력", "경력 사항",
    ],
    "education": [
        r"education", r"courses", r"образование", r"курсы", r"повышение квалификации", r"освіта",
        r"білімі", r"ta['‘ʻ]lim", r"educaci[óo]n", r"formaci[óo]n(?: acad[ée]mica)?", r"formation",
        r"[ée]ducation", r"ausbildung", r"bildungsweg", r"studium", r"educa[çc][ãa]o", r"forma[çc][ãa]o",
        r"istruzione", r"formazione", r"e[ğg]itim", r"wykszta[łl]cenie", r"pendidikan", r"التعليم",
        r"शिक्षा", "教育背景", "教育经历", "学歴", "학력",
    ],
    "skills": [
        r"(?:key |technical |core )?skills", r"(?:ключевые |профессиональные )?навыки", r"компетенции",
        r"навички", r"дағдылар", r"ko['‘ʻ]nikmalar", r"habilidades", r"competencias", r"comp[ée]tences",
        r"kenntnisse", r"f[äa]higkeiten", r"kompetenzen", r"compet[êe]ncias", r"competenze",
        r"yetenekler", r"beceriler", r"umiej[ęe]tno[śs]ci", r"keahlian", r"keterampilan", r"المهارات",
        r"कौशल", "技能", "专业技能", "スキル", "기술", "보유 기술",
    ],
    "languages": [
        r"languages?", r"language skills", r"языки", r"знание языков", r"владение языками",
        r"иностранные языки", r"мови", r"знання мов", r"тілдер", r"tillar", r"til bilish",
        r"idiomas", r"langues", r"sprachen", r"sprachkenntnisse", r"l[íi]nguas", r"lingue",
        r"diller", r"yabanc[ıi] dil(?:ler)?", r"j[ęe]zyki(?: obce)?", r"bahasa", r"اللغات",
        r"भाषाएँ", r"भाषाएं", "语言能力", "语言", "語学", "語学力", "언어", "외국어",
    ],
    "position": [
        r"desired position", r"objective", r"желаемая должность(?: и зарплата)?", r"бажана посада",
        r"puesto deseado", r"poste (?:recherch[ée]|souhait[ée])", r"wunschposition", r"cargo pretendido",
        r"hedef pozisyon", "求职意向", "希望職種", "희망 직무",
    ],
    "other": [
        r"summary", r"profile", r"about(?: me)?", r"contacts?", r"обо мне", r"о себе",
        r"контакты", r"контактная информация", r"certificates?", r"сертификаты", r"projects?",
        r"проекты", r"interests", r"интересы", r"хобби", r"дополнительная информация",
        r"additional information", r"рекомендации", r"references", r"про себе", r"контакти",
        r"perfil", r"resumen", r"contacto", r"profil", r"[àa] propos", r"kontakt", r"sobre mim",
        r"contatti", r"profilo", r"hakk[ıi]mda", r"ileti[şs]im", r"o mnie", r"tentang saya",
        r"نبذة", r"معلومات الاتصال", "个人简介", "自我评价", "联系方式", "自己PR", "連絡先", "자기소개", "연락처",
    ],
}
_HEADING_RE = {
    kind: re.compile(rf"^\s*(?:{'|'.join(p)})\s*[:：]?\s*$", re.IGNORECASE)
    for kind, p in SECTION_HEADINGS.items()
}

# Month names by their first three letters. Where languages disagree on an
# abbreviation the month is left out and only the year is used.
MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
    "янв": 1, "фев": 2, "мар": 3, "апр": 4, "май": 5, "мая": 5, "июн": 6,
    "июл": 7, "авг": 8, "сен": 9, "окт": 10, "ноя": 11, "дек": 12,
    "січ": 1, "лют": 2, "бер": 3, "кві": 4, "тра": 5, "чер": 6, "лип": 7, "сер": 8,
    "вер": 9, "жов": 10, "лис": 11, "гру": 12,
    "ene": 1, "abr": 4, "ago": 8, "dic": 12, "set": 9, "out": 10, "dez": 12,
    "fév": 2, "fev": 2, "avr": 4, "mai": 5, "aoû": 8, "aou": 8, "déc": 12, "mär": 3, "okt": 10,
    "gen": 1, "mag": 5, "giu": 6, "lug": 7, "ott": 10,
    "oca": 1, "şub": 2, "nis": 4, "haz": 6, "tem": 7, "ağu": 8, "eyl": 9, "eki": 10, "kas": 11, "ara": 12,
    "sty": 1, "kwi": 4, "cze": 6, "sie": 8, "wrz": 9, "paź": 10, "lis": 11, "gru": 12,
    "yan": 1, "fev": 2, "iyu": 6, "avg": 8, "sen": 9, "noy": 11, "dek": 12,
}


def _date(prefix: str) -> str:
    """'Mar 2019', 'март 2019', '03/2019', '03.2019' or just '2019'."""
    month = r"[^\W\d_]{3,10}\.?|\d{1,2}"
    return rf"(?:(?P<{prefix}m>{month})[\s./-]*)?(?P<{prefix}y>(?:19|20)\d{{2}})"


_PRESENT = (
    r"present|current|now|today|till now|to date|"
    r"(?:по )?настоящее время|по наст\.? ?вр\.?|н\.\s?в\.|сейчас|текущее время|"
    r"теперішній час|дотепер|қазіргі уақыт\w*|hozirgi vaqt\w*|hozirgacha|"
    r"actualidad|presente|actual|aujourd['’]hui|pr[ée]sent|heute|aktuell|bis heute|atual|atualmente|"
    r"oggi|in corso|g[üu]n[üu]m[üu]z|halen|devam ediyor|obecnie|sekarang|"
    r"至今|现在|現在|현재|حتى الآن|الآن|वर्तमान"
)
DATE_RANGE = re.compile(
    rf"(?<!\d){_date('s')}\s*(?:-|–|—|~|〜|to|по|until|till|bis|à|a|até|al|hasta|до)\s*"
    rf"(?:(?P<present>{_PRESENT})|{_date('e')})(?!\d)",
    re.IGNORECASE,
)

_NUM = r"(\d+(?:[.,]\d+)?)"
STATED_EXPERIENCE = [
    re.compile(rf"{_NUM}\+?\s*(?:years?|yrs?)\s+(?:of\s+)?(?:[a-z-]+\s+){{0,3}}?experience", re.I),
    # "5 años de experiencia", "5 ans d'expérience", "5 Jahre Berufserfahrung",
    # "5 anos de experiência", "5 anni di esperienza", "5 yıl deneyim", "5 lat doświadczenia",
    # "5 років досвіду", "5 жыл тәжірибе", "5 yil tajriba", "5 tahun pengalaman", "5年工作经验"
    re.compile(
        rf"{_NUM}\+?\s*(?:años|ans|jahre?|anos|anni|y[ıi]l(?:l[ıi]k)?|lat|років|рок\w*|жыл\w*|yil\w*|tahun|سنوات|साल|वर्ष)"
        r"\s+(?:de\s+|d['’]\s*|di\s+)?(?:\w+\s+){0,2}?"
        r"(?:experiencia|exp[ée]rience|\w*erfahrung|experi[êe]ncia|esperienza|deneyim\w*|do[śs]wiadczeni\w*|"
        r"досвід\w*|тәжірибе\w*|tajriba\w*|pengalaman|خبرة|अनुभव)",
        re.I,
    ),
    re.compile(rf"{_NUM}\s*年(?:以上)?(?:的)?(?:工作|相关)?(?:经验|経験|経歴)", re.I),
    re.compile(rf"(?:경력|工作经验|工作年限)\s*[:：]?\s*{_NUM}\s*년?年?", re.I),
    re.compile(rf"experience[^\n\d]{{0,30}}?{_NUM}\+?\s*(?:years?|yrs?)(?:\s*(?:and\s*)?(\d+)\s*months?)?", re.I),
    re.compile(rf"опыт\w*[^\n\d]{{0,30}}?{_NUM}\+?\s*(?:год\w*|лет)(?:\s*(\d+)\s*месяц\w*)?", re.I),
    re.compile(rf"{_NUM}\+?\s*(?:год\w*|лет)\s+опыт\w*", re.I),
]

_SEP = r"\s*[:：\-–—]\s*"
NAME_LABEL = re.compile(
    r"^\s*(?:full name|name|фио|ф\.и\.о\.|имя|піб|ім'я|аты-жөні|nombre(?: completo)?|nom complet|nom|"
    r"nome(?: completo)?|vor- und nachname|ad soyad|imię i nazwisko|ism|nama(?: lengkap)?|"
    r"姓名|氏名|名前|이름|성명|الاسم|नाम)" + _SEP + r"(.+)$",
    re.I | re.M,
)
# A Chinese, Japanese or Korean name on its own line ("王芳", "山田 太郎", "김민수").
CJK_NAME = re.compile(r"^(?:[\u4e00-\u9fff]{2,4}|[\u4e00-\u9fff]{1,3}\s[\u4e00-\u9fff]{1,3}|[\uac00-\ud7a3]{2,4})$")


def _is_name_word(word: str) -> bool:
    """A capitalised word of letters, in any alphabet with capital letters."""
    word = word.strip(",")
    if len(word) < 2 or not word[0].isupper():
        return False
    rest = word[1:].replace("-", "").replace("'", "").replace("’", "")
    return rest.isalpha() and rest.islower()

NOT_A_NAME = re.compile(r"resume|curriculum|vitae|\bcv\b|резюме", re.I)
POSITION_LABEL = re.compile(
    r"^\s*(?:desired position|target position|job title|position|objective|"
    r"желаемая должность(?: и зарплата)?|должность|позиция|бажана посада|посада|лауазым|lavozim|"
    r"puesto(?: deseado)?|cargo|poste(?: recherché)?|posizione|wunschposition|pozisyon|stanowisko|posisi|"
    r"求职意向|应聘职位|职位|希望職種|職種|희망 직무|지원 분야|المسمى الوظيفي|الوظيفة|पद)" + _SEP + r"(.+)$",
    re.I | re.M,
)
# Personal details: never read, and never taken for the job title.
PERSONAL = re.compile(
    r"^\s*(?:age|gender|sex|date of birth|born|birthday|nationality|citizenship|marital status|address|"
    r"возраст|пол|дата рождения|родил[ась]{1,2}|гражданство|семейное положение|адрес|вік|стать|"
    r"жасы|жынысы|yosh|jins|edad|sexo|nacionalidad|fecha de nacimiento|âge|sexe|nationalité|"
    r"alter|geschlecht|staatsangehörigkeit|geburtsdatum|idade|età|yaş|cinsiyet|uyruk|wiek|płeć|"
    r"usia|jenis kelamin|年龄|性别|出生|国籍|年齢|性別|나이|성별|العمر|الجنس|आयु|लिंग)\b",
    re.I,
)

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[a-zа-я]{2,}", re.I)
PHONE = re.compile(r"(?<![\w+])\+?\d[\d\s()\-.]{8,}\d(?!\w)")
PHONE_WORDS = re.compile(r"phone|mobile|tel|тел|моб|whatsapp|telegram", re.I)
YEAR = re.compile(r"(?<!\d)(?:19|20)\d{2}(?!\d)")


@dataclass
class ParsedCV:
    name: str = ""
    position: str = ""
    email: str = ""
    phone: str = ""
    experience: float = 0.0
    skills: list[str] = field(default_factory=list)
    languages: list[tuple[str, str | None]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)  # codes, translated in the app

    def as_row(self) -> dict:
        return {
            "name": self.name,
            "position": self.position,
            "email": self.email,
            "phone": self.phone,
            "experience": self.experience,
            "skills": ", ".join(self.skills),
            "languages": format_languages(self.languages),
            "notes": self.notes,
        }


# ------------------------------------------------------------------ helpers


def split_sections(text: str) -> dict[str, str]:
    """Group lines under known headings. Text before any heading is 'header'."""
    sections: dict[str, list[str]] = {"header": []}
    current = "header"
    for line in text.split("\n"):
        kind = next((k for k, rx in _HEADING_RE.items() if rx.match(line)), None)
        if kind:
            current = kind
            sections.setdefault(kind, [])
        else:
            sections.setdefault(current, []).append(line)
    return {k: "\n".join(v) for k, v in sections.items()}


def _is_heading(line: str) -> bool:
    return any(rx.match(line) for rx in _HEADING_RE.values())


def find_email(text: str) -> str:
    m = EMAIL.search(text)
    return m.group(0).rstrip(".") if m else ""


def find_phone(text: str) -> str:
    """The first phone-like number that is not a date range."""
    for line in text.split("\n"):
        for m in PHONE.finditer(line):
            raw = m.group(0).strip()
            digits = re.sub(r"\D", "", raw)
            if not 10 <= len(digits) <= 15:
                continue
            looks_like_phone = raw.startswith("+") or PHONE_WORDS.search(line)
            if not looks_like_phone and ("." in raw or len(YEAR.findall(raw)) >= 2):
                continue  # "03.2018 - 05.2021" and "2018 - 2022" are dates
            return " ".join(raw.split())
    return ""


def find_name(text: str, filename: str) -> tuple[str, bool]:
    """Return (name, found_in_text)."""
    labelled = NAME_LABEL.search(text)
    if labelled:
        return labelled.group(1).strip(), True

    lines = [line.strip(" |") for line in text.split("\n") if line.strip(" |")]
    for line in lines[:8]:
        if NOT_A_NAME.search(line) or _is_heading(line) or EMAIL.search(line):
            continue
        words = line.split()
        if 2 <= len(words) <= 4 and all(_is_name_word(w) for w in words):
            return line, True
        if CJK_NAME.match(line):
            return line, True

    stem = re.sub(r"[_\-.]+", " ", Path(filename).stem)
    stem = NOT_A_NAME.sub(" ", stem)
    stem = re.sub(r"\d+", " ", stem)
    return " ".join(stem.split()).title() or Path(filename).stem, False


def find_position(text: str, sections: dict[str, str], name: str) -> str:
    """The job the person is looking for, if the CV says so."""
    labelled = POSITION_LABEL.search(text)
    if labelled:
        return labelled.group(1).strip()[:80]
    for line in sections.get("position", "").split("\n"):
        if line.strip():
            return line.strip()[:80]
    # Otherwise: a short line right after the name, e.g. "Data Analyst".
    lines = [line.strip(" |") for line in sections.get("header", "").split("\n") if line.strip(" |")]
    if name in lines:
        for line in lines[lines.index(name) + 1: lines.index(name) + 3]:
            if (
                len(line) <= 60
                and not EMAIL.search(line)
                and not find_phone(line)
                and not re.search(r"\d{3}", line)
                and not _is_heading(line)
                and not PERSONAL.search(line)
            ):
                return line
    return ""


def _month(token: str | None, default: int) -> int:
    if not token:
        return default
    token = token.lower().rstrip(".")
    if token.isdigit():
        return min(max(int(token), 1), 12)
    return MONTHS.get(token[:3], default)


def experience_from_dates(text: str, today: date | None = None) -> float | None:
    """Add up job date ranges, counting overlaps once. None if there are none."""
    today = today or date.today()
    # "2018年3月" (Chinese, Japanese) and "2018년 3월" (Korean) -> "3.2018"
    text = re.sub(r"((?:19|20)\d{2})\s*[年년]\s*(\d{1,2})\s*[月월]", r"\2.\1", normalise(text))
    text = re.sub(r"((?:19|20)\d{2})\s*[年년]", r"\1", text)
    intervals = []
    for m in DATE_RANGE.finditer(text):
        sy = int(m.group("sy"))
        sm = _month(m.group("sm"), 1)
        start = sy * 12 + sm - 1  # months counted from year 0; the end is exclusive
        if m.group("present"):
            ey, end = today.year, today.year * 12 + today.month
        else:
            ey = int(m.group("ey"))
            if m.group("em"):
                end = ey * 12 + _month(m.group("em"), 12)  # the end month counts fully
            else:
                end = ey * 12 + (12 if ey == sy else 0)  # "2015 - 2019": 4 years
        if end < start or ey > today.year + 1:
            continue
        intervals.append((start, max(end, start + 1)))

    if not intervals:
        return None
    intervals.sort()
    total, (cur_start, cur_end) = 0, intervals[0]
    for start, end in intervals[1:]:
        if start <= cur_end:
            cur_end = max(cur_end, end)
        else:
            total += cur_end - cur_start
            cur_start, cur_end = start, end
    total += cur_end - cur_start
    return round(total / 12, 1)


def find_experience(text: str, sections: dict[str, str], today: date | None = None) -> tuple[float, str]:
    """Return (years, how): 'stated', 'dates' or 'not_found'."""
    for pattern in STATED_EXPERIENCE:
        m = pattern.search(text)
        if m:
            years = float(m.group(1).replace(",", "."))
            months = m.group(2) if m.lastindex and m.lastindex >= 2 else None
            if months:
                years += int(months) / 12
            return round(years, 1), "stated"

    if "experience" in sections:
        scope = sections["experience"]
    else:
        # Without an experience heading, at least keep study years out.
        scope = "\n".join(v for k, v in sections.items() if k != "education")
    years = experience_from_dates(scope, today)
    if years is not None:
        return years, "dates"
    return 0.0, "not_found"


# ------------------------------------------------------------------ main


def parse_cv(text: str, filename: str, vocab: Vocabulary, today: date | None = None) -> ParsedCV:
    sections = split_sections(text)
    name, name_found = find_name(text, filename)
    years, how = find_experience(text, sections, today)
    skills = vocab.find_skills(text)
    languages = vocab.find_languages(sections.get("languages") or text)

    cv = ParsedCV(
        name=name,
        position=find_position(text, sections, name),
        email=find_email(text),
        phone=find_phone(text),
        experience=years,
        skills=skills,
        languages=languages,
    )
    if not name_found:
        cv.notes.append("name_from_file")
    if how == "dates":
        cv.notes.append("experience_from_dates")
    elif how == "not_found":
        cv.notes.append("experience_not_found")
    if not skills:
        cv.notes.append("no_skills")
    if not languages:
        cv.notes.append("no_languages")
    if not cv.email and not cv.phone:
        cv.notes.append("no_contacts")
    return cv


def parse_cv_file(filename: str, content: bytes, vocab: Vocabulary, today: date | None = None) -> tuple[ParsedCV, str]:
    """Read a CV file. Returns (parsed fields, full text). Raises UnreadableFile."""
    text = extract_text(filename, content)
    return parse_cv(text, filename, vocab, today), text
