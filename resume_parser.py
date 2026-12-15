"""Read CV files (PDF, DOCX, TXT) and turn them into candidate rows.

Extraction is rule-based, like the matching score: a dictionary of skills
and languages, plus simple patterns for the name and years of experience.
Nothing is sent to an external service. Results can be wrong, so the app
shows them in an editable table for HR to check before matching.
"""
from __future__ import annotations

import re
from datetime import date
from io import BytesIO
from pathlib import Path

import pandas as pd

from data import REQUIRED_COLUMNS

SUPPORTED_TYPES = ["pdf", "docx", "txt"]

# Canonical skill name -> patterns (case-insensitive). The canonical names
# are what the matching tab compares against, so "MS Excel" and "Excel"
# in a CV both become "Excel".
SKILLS: dict[str, list[str]] = {
    "Python": [r"python\d?"],
    "SQL": [r"sql", r"postgresql", r"mysql", r"t-sql"],
    "Excel": [r"(?:ms |microsoft )?excel"],
    "Power BI": [r"power ?bi"],
    "Tableau": [r"tableau"],
    "Data Analysis": [r"data analy(?:sis|tics)", r"анализ\w* данных"],
    "Statistics": [r"statistics", r"статистик\w*"],
    "Machine Learning": [r"machine learning", r"машинн\w* обучени\w*"],
    "HR Analytics": [r"hr analytics", r"people analytics", r"hr[- ]аналитик\w*"],
    "Recruitment": [
        r"recruit(?:ment|ing)", r"talent acquisition", r"sourcing",
        r"рекрутинг\w*", r"подбор\w* персонала",
    ],
    "Communication": [r"communication", r"коммуникаци\w*", r"коммуникабельн\w*"],
    "Customer Service": [
        r"customer service", r"клиентск\w* сервис\w*", r"обслуживани\w* клиентов",
    ],
    "Project Management": [r"project management", r"управлени\w* проект\w*"],
    "Agile": [r"agile"],
    "Scrum": [r"scrum"],
    "Jira": [r"jira"],
    "Git": [r"git", r"github", r"gitlab"],
    "JavaScript": [r"javascript", r"js"],
    "Java": [r"java"],
    "Docker": [r"docker"],
    "Figma": [r"figma"],
    "1C": [r"1[cс]"],
    "SAP": [r"sap"],
    "Marketing": [r"marketing", r"маркетинг\w*"],
    "Sales": [r"sales", r"продаж\w*"],
    "Negotiation": [r"negotiation\w*", r"переговор\w*"],
    "Leadership": [r"leadership", r"team lead\w*", r"лидерск\w*", r"лидерств\w*"],
    "Teamwork": [r"teamwork", r"командн\w* работ\w*"],
}

LANGUAGES: dict[str, list[str]] = {
    "English": [r"english", r"англ\w*"],
    "Russian": [r"russian", r"русск\w*"],
    "German": [r"german", r"deutsch", r"немецк\w*"],
    "French": [r"french", r"франц\w*"],
    "Spanish": [r"spanish", r"испанск\w*"],
    "Italian": [r"italian", r"итальянск\w*"],
    "Portuguese": [r"portuguese", r"португальск\w*"],
    "Polish": [r"polish", r"польск\w*"],
    "Ukrainian": [r"ukrainian", r"украинск\w*"],
    "Kazakh": [r"kazakh", r"казахск\w*"],
    "Uzbek": [r"uzbek", r"узбекск\w*"],
    "Turkish": [r"turkish", r"турецк\w*"],
    "Arabic": [r"arabic", r"арабск\w*"],
    "Chinese": [r"chinese", r"mandarin", r"китайск\w*"],
    "Japanese": [r"japanese", r"японск\w*"],
    "Korean": [r"korean", r"корейск\w*"],
}

# Section headings, used to look for languages and job dates in the right place.
SECTION_HEADINGS = {
    "experience": [
        r"(?:work |professional )?experience", r"employment(?: history)?",
        r"work history", r"опыт работы", r"опыт", r"трудовая деятельность",
    ],
    "education": [r"education", r"образование", r"курсы", r"courses"],
    "skills": [r"(?:key |technical )?skills", r"(?:ключевые )?навыки", r"компетенции"],
    "languages": [
        r"languages?", r"language skills", r"языки", r"знание языков",
        r"владение языками", r"иностранные языки",
    ],
    "other": [
        r"summary", r"profile", r"about(?: me)?", r"contacts?", r"обо мне",
        r"о себе", r"контакты", r"certificates?", r"сертификаты",
        r"projects?", r"проекты", r"interests", r"интересы",
    ],
}

MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
    "янв": 1, "фев": 2, "мар": 3, "апр": 4, "май": 5, "мая": 5, "июн": 6,
    "июл": 7, "авг": 8, "сен": 9, "окт": 10, "ноя": 11, "дек": 12,
}

def _date(prefix: str) -> str:
    """'Mar 2019', 'март 2019', '03/2019', '03.2019' or just '2019'."""
    month = r"[a-zа-яё]{3,9}\.?|\d{1,2}"
    return rf"(?:(?P<{prefix}m>{month})[\s./-]*)?(?P<{prefix}y>(?:19|20)\d{{2}})"


_PRESENT = (
    r"present|current|now|today|till now|"
    r"(?:по )?настоящее время|по наст\.? вр\.?|н\.\s?в\.|сейчас|текущее время"
)
DATE_RANGE = re.compile(
    rf"(?<!\d){_date('s')}\s*(?:-|–|—|to|по|until|till)\s*"
    rf"(?:(?P<present>{_PRESENT})|{_date('e')})(?!\d)",
    re.IGNORECASE,
)

_NUM = r"(\d+(?:[.,]\d+)?)"
EXPLICIT_EXPERIENCE = [
    # "5 years of experience", "5+ years of professional experience"
    re.compile(rf"{_NUM}\+?\s*(?:years?|yrs?)\s+(?:of\s+)?(?:[a-z-]+\s+){{0,3}}?experience", re.I),
    # "Total experience: 5 years", "Experience — 4 years 6 months"
    re.compile(
        rf"experience[^\n\d]{{0,30}}?{_NUM}\+?\s*(?:years?|yrs?)(?:\s*(\d+)\s*months?)?", re.I
    ),
    # "Опыт работы — 6 лет 3 месяца", "Опыт: 3 года"
    re.compile(
        rf"опыт\w*[^\n\d]{{0,30}}?{_NUM}\+?\s*(?:год\w*|лет)(?:\s*(\d+)\s*месяц\w*)?", re.I
    ),
    # "5 лет опыта"
    re.compile(rf"{_NUM}\+?\s*(?:год\w*|лет)\s+опыт\w*", re.I),
]

NAME_LABEL = re.compile(r"^\s*(?:name|full name|фио|имя)\s*[:\-–—]\s*(.+)$", re.I | re.M)
NAME_WORD = re.compile(r"^[A-ZА-ЯЁ][a-zа-яё'’-]+$")
NOT_A_NAME = re.compile(r"resume|curriculum|vitae|\bcv\b|резюме", re.I)


def _term(pattern: str) -> re.Pattern:
    """Match a whole word or phrase, not part of a longer word."""
    return re.compile(rf"(?<![\w+#]){pattern}(?![\w+#])", re.IGNORECASE)


_SKILL_RE = {name: [_term(p) for p in pats] for name, pats in SKILLS.items()}
_LANG_RE = {name: [_term(p) for p in pats] for name, pats in LANGUAGES.items()}
_HEADING_RE = {
    kind: re.compile(rf"^\s*(?:{'|'.join(pats)})\s*:?\s*$", re.IGNORECASE)
    for kind, pats in SECTION_HEADINGS.items()
}


# ---------------------------------------------------------------- text


def extract_text(filename: str, content: bytes) -> str:
    """Return the plain text of a PDF, DOCX or TXT file.

    Raises ValueError with a message that can be shown to the user.
    """
    ext = Path(filename).suffix.lower().lstrip(".")
    if ext == "pdf":
        text = _pdf_text(content)
    elif ext == "docx":
        text = _docx_text(content)
    elif ext == "txt":
        text = _txt_text(content)
    elif ext == "doc":
        raise ValueError("old .doc format is not supported; save it as .docx or PDF")
    else:
        raise ValueError(f"unsupported file type '.{ext}'; use PDF, DOCX or TXT")

    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ")
    if not text.strip():
        raise ValueError(
            "no text found; the file may be a scanned image, which is not supported"
        )
    return text


def _pdf_text(content: bytes) -> str:
    from pypdf import PdfReader

    try:
        reader = PdfReader(BytesIO(content))
        if reader.is_encrypted:
            reader.decrypt("")
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception as error:  # pypdf raises many different types
        raise ValueError(f"could not read PDF ({error})") from error


def _docx_text(content: bytes) -> str:
    import docx

    try:
        document = docx.Document(BytesIO(content))
    except Exception as error:
        raise ValueError(f"could not read DOCX ({error})") from error
    lines = [p.text for p in document.paragraphs]
    # Many CV templates put everything inside tables.
    for table in document.tables:
        for row in table.rows:
            seen = set()
            for cell in row.cells:
                if id(cell._tc) not in seen:  # merged cells repeat
                    seen.add(id(cell._tc))
                    lines.append(cell.text)
    return "\n".join(lines)


def _txt_text(content: bytes) -> str:
    for encoding in ("utf-8-sig", "cp1251"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    return content.decode("latin-1")


# ---------------------------------------------------------------- fields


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


def find_terms(text: str, dictionary: dict[str, list[re.Pattern]]) -> list[str]:
    """Canonical names whose patterns occur in text, in dictionary order."""
    return [name for name, patterns in dictionary.items() if any(p.search(text) for p in patterns)]


def find_name(text: str, filename: str) -> tuple[str, bool]:
    """Return (name, found_in_text)."""
    labelled = NAME_LABEL.search(text)
    if labelled:
        return labelled.group(1).strip(), True

    lines = [line.strip() for line in text.split("\n") if line.strip()]
    for line in lines[:6]:
        if NOT_A_NAME.search(line) or any(rx.match(line) for rx in _HEADING_RE.values()):
            continue
        words = line.split()
        if 2 <= len(words) <= 4 and all(NAME_WORD.match(w) for w in words):
            return line, True

    stem = re.sub(r"[_\-.]+", " ", Path(filename).stem)
    stem = re.sub(NOT_A_NAME, " ", stem)
    return " ".join(stem.split()).title() or Path(filename).stem, False


def _month(token: str | None, default: int) -> int:
    if not token:
        return default
    token = token.lower().rstrip(".")
    if token.isdigit():
        return min(max(int(token), 1), 12)
    return MONTHS.get(token[:3], default)


def experience_from_dates(text: str, today: date | None = None) -> float | None:
    """Add up job date ranges (overlaps counted once). None if no ranges."""
    today = today or date.today()
    intervals = []
    for m in DATE_RANGE.finditer(text):
        sy = int(m.group("sy"))
        sm = _month(m.group("sm"), 1)
        if m.group("present"):
            ey, em = today.year, today.month
        else:
            ey = int(m.group("ey"))
            em = _month(m.group("em"), 12 if ey == sy else 1)
        start, end = sy * 12 + sm - 1, ey * 12 + em - 1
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
    """Return (years, how it was found): 'stated', 'dates' or 'not found'."""
    for pattern in EXPLICIT_EXPERIENCE:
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
    return 0.0, "not found"


def _canonical(value: str, dictionary: dict[str, list[re.Pattern]]) -> str:
    text = " ".join(str(value).split())
    if not text:
        return ""
    for name, patterns in dictionary.items():
        if text.lower() == name.lower() or any(p.fullmatch(text) for p in patterns):
            return name
    found = find_terms(text, dictionary)
    return found[0] if len(found) == 1 else text


def canonical_skill(value: str) -> str:
    """'MS Excel' -> 'Excel', 'Advanced Excel' -> 'Excel'; unknown skills are kept as typed."""
    return _canonical(value, _SKILL_RE)


def canonical_language(value: str) -> str:
    """'английский' -> 'English'; unknown languages are kept as typed."""
    return _canonical(value, _LANG_RE)


SKILL_NAMES = list(SKILLS)
LANGUAGE_NAMES = list(LANGUAGES)


def parse_resume(text: str, filename: str, today: date | None = None) -> dict:
    """Turn the text of one CV into a candidate row plus notes for HR."""
    sections = split_sections(text)
    name, name_found = find_name(text, filename)
    years, how = find_experience(text, sections, today)
    skills = find_terms(text, _SKILL_RE)
    lang_scope = sections.get("languages") or text
    languages = find_terms(lang_scope, _LANG_RE)

    notes = []
    if not name_found:
        notes.append("name taken from file name")
    if how == "dates":
        notes.append("experience added up from job dates")
    elif how == "not found":
        notes.append("experience not found, set to 0")
    if not skills:
        notes.append("no known skills found")
    if not languages:
        notes.append("no languages found")

    return {
        "Name": name,
        "Experience": years,
        "Skills": ", ".join(skills),
        "Languages": ", ".join(languages),
        "Status": "Applied",
        "Source": "CV upload",
        "Notes": "; ".join(notes) or "OK",
    }


def parse_files(files: list[tuple[str, bytes]], today: date | None = None) -> tuple[pd.DataFrame, list[str]]:
    """Parse (filename, bytes) pairs.

    Returns (table, problems): one row per readable file with the candidate
    columns plus File and Notes, and a message for each file that failed.
    """
    rows, problems = [], []
    for filename, content in files:
        try:
            text = extract_text(filename, content)
        except ValueError as error:
            problems.append(f"{filename}: {error}")
            continue
        row = parse_resume(text, filename, today)
        row["File"] = filename
        rows.append(row)

    columns = REQUIRED_COLUMNS + ["File", "Notes"]
    table = pd.DataFrame(rows)
    if table.empty:
        return pd.DataFrame(columns=columns), problems
    table.insert(0, "ID", [f"CV{i:03d}" for i in range(1, len(table) + 1)])
    return table[columns], problems
