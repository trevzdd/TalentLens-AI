"""Reading scanned CVs and photos of CVs with Tesseract OCR.

Tesseract is a free program, installed separately (see README, "Scanned CVs").
Without it everything else works; scans and photos are then reported as
unreadable with a hint how to enable them.

For each image Tesseract first finds the writing system (Latin, Cyrillic,
Arabic...) and how the page is turned, so a photo taken sideways is read too,
and only the languages of that writing system are used.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

# Tesseract language codes per writing system, in order of preference.
SCRIPT_LANGUAGES = {
    "Latin": ["eng", "uzb", "tur", "aze", "tuk", "deu", "fra", "spa", "por", "ita", "pol", "nld", "vie", "ind",
              "ron", "ces", "hun", "swe"],
    # English second: Cyrillic CVs are full of Latin words (Excel, SQL, e-mails).
    "Cyrillic": ["rus", "eng", "ukr", "kaz", "uzb_cyrl", "kir", "tgk", "bel", "bul", "srp", "mkd", "mon"],
    "Arabic": ["ara", "fas", "urd", "eng"],
    "Han": ["chi_sim", "chi_tra", "jpn", "eng"],
    "Japanese": ["jpn", "eng"],
    "Hangul": ["kor", "eng"],
    "Devanagari": ["hin", "mar", "nep", "eng"],
    "Hebrew": ["heb", "eng"],
    "Greek": ["ell", "eng"],
    "Thai": ["tha", "eng"],
    "Bengali": ["ben", "eng"],
    "Georgian": ["kat", "eng"],
    "Armenian": ["hye", "eng"],
}
DEFAULT_LANGUAGES = ["eng", "rus"]
MAX_PAGES = 10  # of a scanned PDF
TIMEOUT = 120  # seconds per page

_PLACES = [
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    "/opt/homebrew/bin/tesseract",
    "/usr/local/bin/tesseract",
    "/usr/bin/tesseract",
]


@lru_cache(maxsize=1)
def tesseract_path() -> str | None:
    """The Tesseract program: TALENTLENS_TESSERACT, the PATH, or its usual install folders."""
    for place in [os.environ.get("TALENTLENS_TESSERACT"), shutil.which("tesseract"), *_PLACES]:
        if place and Path(place).is_file():
            return place
    return None


def _run(args: list[str], timeout: float = TIMEOUT) -> str:
    extra = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}
    done = subprocess.run(
        [tesseract_path(), *args], capture_output=True, timeout=timeout, check=False, **extra,
    )
    return done.stdout.decode("utf-8", errors="replace")


@lru_cache(maxsize=1)
def installed_languages() -> tuple[str, ...]:
    if not tesseract_path():
        return ()
    try:
        lines = _run(["--list-langs"], timeout=30).splitlines()
    except (OSError, subprocess.SubprocessError):
        return ()
    return tuple(x.strip() for x in lines[1:] if x.strip() and x.strip() != "osd")


def available() -> bool:
    return bool(installed_languages())


# Tesseract's language codes and the usual ones (for showing language names).
_CODES = {
    "eng": "en", "rus": "ru", "ukr": "uk", "kaz": "kk", "uzb": "uz", "uzb_cyrl": "uz_Cyrl", "kir": "ky",
    "tgk": "tg", "aze": "az", "tuk": "tk", "tur": "tr", "deu": "de", "fra": "fr", "spa": "es", "por": "pt",
    "ita": "it", "pol": "pl", "nld": "nl", "vie": "vi", "ind": "id", "ron": "ro", "ces": "cs", "hun": "hu",
    "swe": "sv", "bel": "be", "bul": "bg", "srp": "sr", "mkd": "mk", "mon": "mn", "ara": "ar", "fas": "fa",
    "urd": "ur", "chi_sim": "zh_Hans", "chi_tra": "zh_Hant", "jpn": "ja", "kor": "ko", "hin": "hi", "mar": "mr",
    "nep": "ne", "heb": "he", "ell": "el", "tha": "th", "ben": "bn", "kat": "ka", "hye": "hy",
}


def language_names(ui_language: str = "en") -> list[str]:
    """Names of the installed OCR languages, in the interface language."""
    from babel import Locale, UnknownLocaleError

    names = []
    for code in installed_languages():
        try:
            names.append(Locale.parse(_CODES[code]).get_display_name(ui_language))
        except (KeyError, ValueError, UnknownLocaleError):
            names.append(code)
    return sorted(names, key=str.lower)


def _languages(script: str | None) -> str:
    installed = installed_languages()
    for wanted in (SCRIPT_LANGUAGES.get(script or "", []), DEFAULT_LANGUAGES):
        chosen = [lang for lang in wanted if lang in installed]
        if chosen:
            return "+".join(chosen)
    return installed[0]


def image_to_text(image) -> str:
    """Text of a PIL image. Returns "" when nothing can be read."""
    image = _prepare(image)
    with tempfile.TemporaryDirectory() as folder:
        path = str(Path(folder) / "page.png")
        image.save(path)
        script, rotate = _orientation(path)
        if rotate:
            image.rotate(-rotate, expand=True).save(path)
        try:
            return fix_case(_run([path, "stdout", "-l", _languages(script), "--psm", "3"]))
        except (OSError, subprocess.SubprocessError):
            return ""


def fix_case(text: str) -> str:
    """Some capital letters look like small ones (И и, О о, К к) and come out small:
    "иванова Мария Сергеевна" becomes "Иванова Мария Сергеевна" again."""
    lines = []
    for line in text.split("\n"):
        words = line.split()
        if len(words) >= 2 and words[0][:1].islower() and all(w[:1].isupper() for w in words[1:3]):
            line = line.replace(words[0], words[0][:1].upper() + words[0][1:], 1)
        lines.append(line)
    return "\n".join(lines)


def _prepare(image):
    """Grey, not too small and not huge: what Tesseract reads best and fastest."""
    from PIL import Image

    image = image.convert("L")
    longest = max(image.size)
    # A page scanned at 150 dpi or a small photo has letters too small to read well:
    # make the page about as big as a 250 dpi scan. Very big photos only cost time.
    factor = min(3.0, 3000 / longest) if longest < 3000 else min(1.0, 4500 / longest)
    if factor != 1.0:
        image = image.resize((round(image.width * factor), round(image.height * factor)), Image.LANCZOS)
    return image


_ROTATE = re.compile(r"Rotate:\s*(\d+)")
_SCRIPT = re.compile(r"Script:\s*(\w+)")


def _orientation(path: str) -> tuple[str | None, int]:
    """(writing system, degrees to turn the page) found by Tesseract, if it can tell."""
    try:
        report = _run([path, "stdout", "--psm", "0"], timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None, 0
    script, rotate = _SCRIPT.search(report), _ROTATE.search(report)
    return (script.group(1) if script else None), (int(rotate.group(1)) % 360 if rotate else 0)
