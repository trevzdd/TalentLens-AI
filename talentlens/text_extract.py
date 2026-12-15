"""Plain text from CV and job description files (PDF, DOCX, RTF, TXT)."""
from __future__ import annotations

from io import BytesIO
from pathlib import Path

SUPPORTED_TYPES = ["pdf", "docx", "rtf", "txt"]


class UnreadableFile(ValueError):
    """The file cannot be turned into text. `code` says why (for translation)."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail


def extract_text(filename: str, content: bytes) -> str:
    ext = Path(filename).suffix.lower().lstrip(".")
    if ext == "pdf":
        text = _pdf(content)
    elif ext == "docx":
        text = _docx(content)
    elif ext == "rtf":
        text = _rtf(content)
    elif ext == "txt":
        text = _decode(content)
    elif ext == "doc":
        raise UnreadableFile("old_doc")
    else:
        raise UnreadableFile("unsupported", ext)

    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ").replace("\t", " ")
    if not text.strip():
        raise UnreadableFile("no_text")
    return text


def _pdf(content: bytes) -> str:
    from pypdf import PdfReader

    try:
        reader = PdfReader(BytesIO(content))
        if reader.is_encrypted:
            reader.decrypt("")
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception as error:  # pypdf raises many different types
        raise UnreadableFile("broken", str(error)) from error


def _docx(content: bytes) -> str:
    import docx

    try:
        document = docx.Document(BytesIO(content))
    except Exception as error:
        raise UnreadableFile("broken", str(error)) from error
    lines = [p.text for p in document.paragraphs]
    # Many CV templates are laid out as tables. One row = one line, so that
    # "English | B2" stays together.
    for table in document.tables:
        for row in table.rows:
            cells, seen = [], set()
            for cell in row.cells:
                if id(cell._tc) not in seen:  # merged cells repeat
                    seen.add(id(cell._tc))
                    if cell.text.strip():
                        cells.append(" ".join(cell.text.split()))
            lines.append(" | ".join(cells))
    return "\n".join(lines)


def _rtf(content: bytes) -> str:
    from striprtf.striprtf import rtf_to_text

    try:
        return rtf_to_text(_decode(content), errors="ignore")
    except Exception as error:
        raise UnreadableFile("broken", str(error)) from error


def _decode(content: bytes) -> str:
    for encoding in ("utf-8-sig", "cp1251"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    return content.decode("latin-1")
