"""Turn a job description into matching requirements.

Uses the same skill and language dictionary as the CV reader, so both
sides of a match use the same names. Rule-based; HR edits the result.
"""
from __future__ import annotations

import re

from resume_parser import _LANG_RE, _SKILL_RE, extract_text, find_terms

# A line that starts a "nice to have" block, or marks one line as optional.
NICE = re.compile(
    r"nice[- ]to[- ]have|would be a plus|(?:is|are|will be) a (?:big )?plus|\bplus\b:?\s*$|"
    r"preferred|desirable|bonus points|advantage|"
    r"желательно|будет плюсом|будет преимуществом|преимуществом будет|"
    r"приветствуется|плюсом будет|дополнительным плюсом",
    re.IGNORECASE,
)
# Headings that end a "nice to have" block.
OTHER_HEADING = re.compile(
    r"^\s*(?:requirements|required|must[- ]have|qualifications|responsibilities|"
    r"what you(?:'ll| will) do|we offer|benefits|about (?:us|the role)|conditions|"
    r"требования|обязательно|обязанности|задачи|мы предлагаем|условия|о компании)\b",
    re.IGNORECASE,
)
TITLE_LABEL = re.compile(
    r"^\s*(?:job title|position|role|vacancy|должность|вакансия|позиция)\s*[:\-–—]\s*(.+)$",
    re.IGNORECASE | re.MULTILINE,
)
NO_EXPERIENCE = re.compile(
    r"no (?:prior )?experience (?:is )?(?:required|needed)|без опыта|опыт не требуется|"
    r"опыт не обязателен",
    re.IGNORECASE,
)

_N = r"(\d+(?:[.,]\d+)?)"
_RANGE = r"(?:\s*(?:-|–|—|to|до)\s*\d+)?"
_YEARS = r"\+?\s*(?:years?|yrs?)"
_LET = r"\+?\s*(?:год\w*|лет)"
MIN_EXPERIENCE = [
    re.compile(rf"(?:at least|minimum(?: of)?|min\.?|over|more than)\s*{_N}{_YEARS}", re.I),
    re.compile(rf"{_N}{_RANGE}{_YEARS}['’]?\s+(?:of\s+)?(?:[a-z-]+\s+){{0,3}}?experience", re.I),
    re.compile(rf"experience[^\n\d]{{0,40}}?{_N}{_RANGE}{_YEARS}", re.I),
    re.compile(rf"опыт\w*[^\n\d]{{0,40}}?{_N}{_RANGE}{_LET}", re.I),
    re.compile(rf"(?:от|не менее|более|минимум)\s*{_N}{_LET}", re.I),
    re.compile(rf"{_N}{_RANGE}{_LET}\s+опыт\w*", re.I),
]


def _clean(line: str) -> str:
    return line.strip().strip("*#•-–— \t")


def _is_nice_heading(line: str) -> bool:
    """'Nice to have:' starts a block; 'Tableau is a plus' is a single line."""
    line = _clean(line)
    if line.endswith(":"):
        return len(line) <= 60
    return len(line.split()) <= 4 and not find_terms(line, _SKILL_RE)


def find_title(text: str) -> str:
    labelled = TITLE_LABEL.search(text)
    if labelled:
        return labelled.group(1).strip()
    for line in text.split("\n"):
        line = _clean(line)
        if line:
            if len(line) <= 80 and not OTHER_HEADING.match(line) and not NICE.search(line):
                return line
            break
    return ""


def find_min_experience(text: str) -> float | None:
    """Lowest number of years the text asks for; 0 if it says none is needed."""
    if NO_EXPERIENCE.search(text):
        return 0.0
    for pattern in MIN_EXPERIENCE:
        m = pattern.search(text)
        if m:
            return float(m.group(1).replace(",", "."))
    return None


def split_must_nice(text: str) -> tuple[str, str]:
    """Separate text into (required part, nice-to-have part)."""
    must, nice = [], []
    in_nice = False
    for line in text.split("\n"):
        if NICE.search(line):
            if _is_nice_heading(line):
                in_nice = True  # a heading such as "Nice to have:"
            else:
                nice.append(line)  # one line such as "Tableau is a plus"
                continue
        elif OTHER_HEADING.match(_clean(line)):
            in_nice = False
        (nice if in_nice else must).append(line)
    return "\n".join(must), "\n".join(nice)


def parse_job(text: str) -> dict:
    """Return title, must-have skills, nice-to-have skills, languages and min experience."""
    must_text, nice_text = split_must_nice(text)
    must = find_terms(must_text, _SKILL_RE)
    nice = [s for s in find_terms(nice_text, _SKILL_RE) if s not in must]
    languages = find_terms(text, _LANG_RE)
    years = find_min_experience(text)

    notes = []
    if not must and not nice:
        notes.append("no known skills found: add them by hand")
    if years is None:
        notes.append("no experience requirement found: set to 0")
    if not languages:
        notes.append("no language requirement found")

    return {
        "title": find_title(text),
        "must_skills": must,
        "nice_skills": nice,
        "languages": languages,
        "min_experience": years or 0.0,
        "notes": notes,
    }


def parse_job_file(filename: str, content: bytes) -> dict:
    """Read a job description file (PDF, DOCX, TXT) and parse it."""
    return parse_job(extract_text(filename, content))
