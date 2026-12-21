"""Scanned CVs and photos of CVs, read with Tesseract OCR when it is installed."""
from io import BytesIO

import pytest
from PIL import Image

from conftest import FIXTURES, TODAY
from talentlens import ocr
from talentlens.cv_parser import parse_cv_file
from talentlens.text_extract import UnreadableFile, extract_text

needs_tesseract = pytest.mark.skipif(
    not ocr.available() or not {"rus", "eng"} <= set(ocr.installed_languages()),
    reason="Tesseract OCR with Russian and English is not installed",
)


def check_ivanova(cv):
    assert cv.name == "Иванова Мария Сергеевна"
    assert cv.position == "Бухгалтер"
    assert cv.email == "maria.ivanova@example.com"
    assert cv.phone == "+998 90 123 45 67"
    assert cv.experience == pytest.approx(12.2, abs=0.05)
    assert {"Accounting", "1C", "Excel", "Payroll"} <= set(cv.skills)
    assert set(cv.languages) == {("Russian", "Native"), ("English", "B1"), ("Uzbek", "C1")}
    assert cv.notes[0] == "read_by_ocr"  # HR is told to check the details


@needs_tesseract
@pytest.mark.parametrize("file_name", ["scan_ivanova.jpg", "scan_ivanova.pdf"])
def test_scan_and_photo_are_read(file_name, vocab):
    cv, _ = parse_cv_file(file_name, (FIXTURES / file_name).read_bytes(), vocab, today=TODAY)
    check_ivanova(cv)


@needs_tesseract
@pytest.mark.parametrize("degrees", [90, 180, 270])
def test_photo_taken_sideways(degrees, vocab):
    image = Image.open(FIXTURES / "scan_ivanova.jpg").rotate(degrees, expand=True)
    buffer = BytesIO()
    image.save(buffer, "PNG")
    cv, _ = parse_cv_file("photo.png", buffer.getvalue(), vocab, today=TODAY)
    check_ivanova(cv)


def test_without_tesseract_scans_ask_for_it(monkeypatch):
    monkeypatch.setattr(ocr, "installed_languages", lambda: ())
    for file_name in ("scan_ivanova.jpg", "scan_ivanova.pdf"):
        with pytest.raises(UnreadableFile) as error:
            extract_text(file_name, (FIXTURES / file_name).read_bytes())
        assert error.value.code == "needs_ocr"


def test_pdf_with_text_is_not_sent_to_ocr(monkeypatch):
    def fail(*args):
        raise AssertionError("OCR must not run")
    monkeypatch.setattr(ocr, "image_to_text", fail)
    assert "James Carter" in extract_text("james_carter.pdf", (FIXTURES / "james_carter.pdf").read_bytes())


def test_broken_image(monkeypatch):
    monkeypatch.setattr(ocr, "installed_languages", lambda: ("eng",))
    with pytest.raises(UnreadableFile) as error:
        extract_text("photo.jpg", b"not a picture")
    assert error.value.code == "broken"


def test_languages_follow_the_writing_system(monkeypatch):
    monkeypatch.setattr(ocr, "installed_languages", lambda: ("ara", "eng", "kaz", "rus", "uzb", "uzb_cyrl"))
    assert ocr._languages("Cyrillic") == "rus+eng+kaz+uzb_cyrl"
    assert ocr._languages("Latin") == "eng+uzb"
    assert ocr._languages("Arabic") == "ara+eng"
    assert ocr._languages("Hangul") == "eng"  # Korean is not installed
    assert ocr._languages(None) == "eng+rus"


def test_capital_letters_that_look_small():
    assert ocr.fix_case("иванова Мария Сергеевна\nопыт работы") == "Иванова Мария Сергеевна\nопыт работы"


def test_language_names_for_settings(monkeypatch):
    monkeypatch.setattr(ocr, "installed_languages", lambda: ("eng", "rus", "uzb_cyrl", "xyz"))
    assert ocr.language_names("ru") == ["xyz", "английский", "русский", "узбекский (кириллица)"]
