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
        pages = [page.extract_text() or "" for page in reader.pages]
        title = _largest_line(reader.pages[0]) if reader.pages else ""
    except Exception as error:  # pypdf raises many different types
        raise UnreadableFile("broken", str(error)) from error
    text = "\n".join(pages)
    first_lines = [line.strip() for line in text.split("\n") if line.strip()][:3]
    if title and title not in first_lines:
        # Two-column layouts (LinkedIn and many templates) put the sidebar first, so the
        # name, printed in the biggest letters, ends up deep in the text. Put it in front.
        text = title + "\n" + text
    return text


def _largest_line(page) -> str:
    """The text printed clearly bigger than everything else on the page (usually the name)."""
    chunks: list[tuple[float, float, str]] = []

    def visit(text, cm, tm, font_dict, font_size):
        if text.strip():
            scale = (tm[0] ** 2 + tm[1] ** 2) ** 0.5 * (cm[0] ** 2 + cm[1] ** 2) ** 0.5
            chunks.append((round(font_size * scale, 1), round(tm[5] * cm[3] + cm[5], 0), text))

    try:
        page.extract_text(visitor_text=visit)
    except Exception:
        return ""
    sizes = sorted({size for size, _, _ in chunks}, reverse=True)
    if len(sizes) < 2 or sizes[0] < sizes[1] + 2:
        return ""
    biggest = [c for c in chunks if c[0] == sizes[0]]
    line = " ".join(" ".join(text.split()) for _, y, text in biggest if y == biggest[0][1])
    return line if 1 <= len(line.split()) <= 5 and len(line) <= 60 else ""


def _docx(content: bytes) -> str:
    import docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    try:
        document = docx.Document(BytesIO(content))
    except Exception as error:
        raise UnreadableFile("broken", str(error)) from error

    lines: list[str] = []
    # Contacts are often in the page header; read it first, once.
    seen_headers = set()
    for section in document.sections:
        for part in (section.first_page_header, section.header):
            try:
                if part.is_linked_to_previous and seen_headers:
                    continue
                text = "\n".join(p.text for p in part.paragraphs if p.text.strip())
            except Exception:
                continue
            if text and text not in seen_headers:
                seen_headers.add(text)
                lines.append(text)
    # The body in page order: paragraphs and tables as they come.
    for child in document.element.body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            lines.append(Paragraph(child, document).text)
        elif tag == "tbl":
            lines.extend(_table_lines(Table(child, document)))
    return "\n".join(lines)


def _table_lines(table) -> list[str]:
    """One table row = one line, so that "English | B2" stays together.

    A label cell ("Name:", "Phone:") is joined to its value with a space, so the
    line reads like "Name: Lena Schneider".
    """
    lines = []
    for row in table.rows:
        cells, seen = [], set()
        for cell in row.cells:
            if id(cell._tc) in seen:  # merged cells repeat
                continue
            seen.add(id(cell._tc))
            text = " ".join(cell.text.split())
            if not text:
                continue
            if cells and cells[-1].endswith((":", "：")):
                cells[-1] = f"{cells[-1]} {text}"
            else:
                cells.append(text)
        lines.append(" | ".join(cells))
        for cell in row.cells:  # tables inside cells (two-column templates)
            for inner in cell.tables:
                lines.extend(_table_lines(inner))
    return lines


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
