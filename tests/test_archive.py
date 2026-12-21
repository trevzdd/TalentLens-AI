"""HR can upload one ZIP archive with many CVs instead of picking every file."""
import zipfile
from io import BytesIO

import pytest

from conftest import FIXTURES
from talentlens import text_extract
from talentlens.text_extract import unpack_uploads


def make_zip(files: dict[str, bytes]) -> bytes:
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def test_cvs_inside_an_archive_are_read():
    pdf = (FIXTURES / "james_carter.pdf").read_bytes()
    archive = make_zip({
        "March/james_carter.pdf": pdf,
        "April/li_wei.txt": (FIXTURES / "li_wei.txt").read_bytes(),
        "April/photo.jpg": b"\xff\xd8\xff",
        "__MACOSX/April/._li_wei.txt": b"x",
        "April/~$draft.docx": b"x",
        ".DS_Store": b"x",
    })
    files, problems = unpack_uploads([("cvs.zip", archive), ("anna.docx", b"docx bytes")])
    assert [name for name, _ in files] == ["james_carter.pdf", "li_wei.txt", "anna.docx"]
    assert files[0][1] == pdf
    assert problems == [("cvs.zip → photo.jpg", "unsupported")]  # system files are skipped quietly


def test_same_names_stay_apart():
    archive = make_zip({"a/cv.txt": b"one", "b/cv.txt": b"two", "c/CV.txt": b"three"})
    files, _ = unpack_uploads([("cvs.zip", archive), ("cv.txt", b"four")])
    assert [name for name, _ in files] == ["cv.txt", "cv (2).txt", "CV (3).txt", "cv (4).txt"]
    assert [content for _, content in files] == [b"one", b"two", b"three", b"four"]


def test_windows_cyrillic_file_names():
    """Archives made by Windows tools often store names in the DOS code page, without a UTF-8 mark."""
    archive = make_zip({"AAAAAA.txt": b"CV"})
    name = "Иванов.txt".encode("cp866")
    archive = archive.replace(b"AAAAAA.txt", name)
    files, _ = unpack_uploads([("cvs.zip", archive)])
    assert files[0][0] == "Иванов.txt"


def test_broken_and_protected_archives():
    _, problems = unpack_uploads([("cvs.zip", b"this is not an archive")])
    assert problems == [("cvs.zip", "archive")]

    archive = bytearray(make_zip({"cv.txt": b"secret"}))
    central = archive.find(b"PK\x01\x02")
    archive[central + 8] |= 0x1  # mark the file as encrypted
    _, problems = unpack_uploads([("cvs.zip", bytes(archive))])
    assert problems == [("cvs.zip", "archive")]


def test_too_big_archives_are_refused(monkeypatch):
    monkeypatch.setattr(text_extract, "ARCHIVE_MAX_FILES", 2)
    files, problems = unpack_uploads([("cvs.zip", make_zip({f"{i}.txt": b"CV" for i in range(3)}))])
    assert files == [] and problems == [("cvs.zip", "archive_too_big")]

    monkeypatch.setattr(text_extract, "ARCHIVE_MAX_FILES", 500)
    monkeypatch.setattr(text_extract, "ARCHIVE_MAX_FILE_BYTES", 1000)
    _, problems = unpack_uploads([("cvs.zip", make_zip({"cv.txt": b"x" * 5000}))])  # 5 KB packs into a few bytes
    assert problems == [("cvs.zip", "archive_too_big")]


@pytest.mark.parametrize("code", ["archive", "archive_too_big"])
def test_reasons_are_translated(code):
    import json
    for path in (FIXTURES.parent.parent / "talentlens" / "locales").glob("*.json"):
        assert json.loads(path.read_text())[f"unreadable.{code}"], path.stem
