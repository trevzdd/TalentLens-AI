"""Plain text from CV and job description files.

PDF, DOCX, DOC (Word 97-2003), ODT, RTF, HTML and TXT. Only PDF, DOCX and RTF
need extra packages; the rest is read with Python's standard library.
Scanned PDFs and photos (JPG, PNG...) are read with Tesseract OCR when it is
installed (see ocr.py).
"""
from __future__ import annotations

import logging
import re
import struct
import zipfile
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree

IMAGE_TYPES = ["jpg", "jpeg", "png", "webp", "tif", "tiff", "bmp"]
SUPPORTED_TYPES = ["pdf", "docx", "doc", "odt", "rtf", "txt", "html", "htm", *IMAGE_TYPES]
# A PDF with fewer letters than this is taken for a scan.
SCAN_LETTERS = 80

# pypdf reports every small defect of a PDF as a warning; they mean nothing to HR
# and would fill the window the app runs in.
logging.getLogger("pypdf").setLevel(logging.ERROR)


class UnreadableFile(ValueError):
    """The file cannot be turned into text. `code` says why (for translation)."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail


# A ZIP archive of CVs is opened and every CV inside is read. Limits keep a
# broken or malicious archive from filling the memory.
ARCHIVE_MAX_FILES = 500
ARCHIVE_MAX_BYTES = 500 * 1024 * 1024
ARCHIVE_MAX_FILE_BYTES = 50 * 1024 * 1024


def unpack_uploads(files: list[tuple[str, bytes]]) -> tuple[list[tuple[str, bytes]], list[tuple[str, str]]]:
    """Replace each ZIP archive by the CV files inside it.

    Returns (files as (name, content), problems as (name, reason code)).
    Names stay unique, so two "cv.pdf" from different folders do not mix up.
    """
    out: list[tuple[str, bytes]] = []
    problems: list[tuple[str, str]] = []
    for name, content in files:
        if Path(name).suffix.lower() != ".zip":
            out.append((name, content))
            continue
        try:
            inner, skipped = _unzip(content)
        except UnreadableFile as error:
            problems.append((name, error.code))
            continue
        out += inner
        if skipped:  # one line per archive, not one per photo or spreadsheet in it
            listed = ", ".join(skipped[:5]) + (f" (+{len(skipped) - 5})" if len(skipped) > 5 else "")
            problems.append((f"{name} → {listed}", "unsupported"))
    return _unique_names(out), problems


def _unzip(content: bytes) -> tuple[list[tuple[str, bytes]], list[str]]:
    try:
        archive = zipfile.ZipFile(BytesIO(content))
        members = [i for i in archive.infolist() if not i.is_dir()]
    except (zipfile.BadZipFile, OSError, ValueError, EOFError) as error:
        raise UnreadableFile("archive", str(error)) from error
    files, skipped, total = [], [], 0
    for info in members:
        name = _zip_name(info)
        base = name.replace("\\", "/").rsplit("/", 1)[-1]
        if not base or base.startswith((".", "~$")) or "__MACOSX/" in name:
            continue  # system files of macOS and Office, not CVs
        if Path(base).suffix.lower().lstrip(".") not in SUPPORTED_TYPES:
            skipped.append(base)
            continue
        if len(files) >= ARCHIVE_MAX_FILES or info.file_size > ARCHIVE_MAX_FILE_BYTES:
            raise UnreadableFile("archive_too_big")
        try:
            with archive.open(info) as member:
                data = member.read(ARCHIVE_MAX_FILE_BYTES + 1)
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError, OSError, ValueError, EOFError) as error:
            raise UnreadableFile("archive", str(error)) from error  # RuntimeError: password-protected
        total += len(data)
        if len(data) > ARCHIVE_MAX_FILE_BYTES or total > ARCHIVE_MAX_BYTES:
            raise UnreadableFile("archive_too_big")
        files.append((base, data))
    return files, skipped


def _zip_name(info: zipfile.ZipInfo) -> str:
    """File names in archives made on Windows are often in the old local code page."""
    if info.flag_bits & 0x800:
        return info.filename  # marked as UTF-8
    raw = info.filename.encode("cp437")
    for encoding in ("utf-8", "cp866", "cp1251"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return info.filename


def _unique_names(files: list[tuple[str, bytes]]) -> list[tuple[str, bytes]]:
    seen: set[str] = set()
    out = []
    for name, content in files:
        unique, n = name, 1
        while unique.lower() in seen:
            n += 1
            unique = f"{Path(name).stem} ({n}){Path(name).suffix}"
        seen.add(unique.lower())
        out.append((unique, content))
    return out


def extract_text(filename: str, content: bytes) -> str:
    return extract(filename, content)[0]


def extract(filename: str, content: bytes) -> tuple[str, bool]:
    """(text, whether it was read from a scan or a photo by OCR)."""
    ext = Path(filename).suffix.lower().lstrip(".")
    by_ocr = False
    if ext == "pdf":
        text = _pdf(content)
        if _letters(text) < SCAN_LETTERS:
            scanned = _scanned_pdf(content)
            if _letters(scanned) > _letters(text):
                text, by_ocr = scanned, True
    elif ext in IMAGE_TYPES:
        text, by_ocr = _image(content), True
    elif ext == "docx":
        text = _docx(content)
    elif ext == "rtf":
        text = _rtf(content)
    elif ext == "txt":
        text = _decode(content)
    elif ext == "doc":
        text = _doc(content)
    elif ext == "odt":
        text = _odt(content)
    elif ext in ("html", "htm"):
        text = _html(_decode(content))
    else:
        raise UnreadableFile("unsupported", ext)

    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ").replace("\t", " ")
    if not text.strip():
        raise UnreadableFile("no_text")
    return text, by_ocr


def _letters(text: str) -> int:
    return sum(ch.isalpha() for ch in text)


def _image(content: bytes) -> str:
    from PIL import Image, ImageOps, UnidentifiedImageError

    from talentlens import ocr

    if not ocr.available():
        raise UnreadableFile("needs_ocr")
    try:
        image = Image.open(BytesIO(content))
        image = ImageOps.exif_transpose(image)  # phone photos store "turned" as a mark
    except (UnidentifiedImageError, OSError, ValueError) as error:
        raise UnreadableFile("broken", str(error)) from error
    return ocr.image_to_text(image)


def _scanned_pdf(content: bytes) -> str:
    """Text of a PDF made of page pictures (a scan), page by page."""
    from pypdf import PdfReader

    from talentlens import ocr

    if not ocr.available():
        raise UnreadableFile("needs_ocr")
    pages = []
    try:
        reader = PdfReader(BytesIO(content))
        for page in reader.pages[: ocr.MAX_PAGES]:
            pages.append(_page_pictures(page))
    except UnreadableFile:
        raise
    except Exception as error:  # pypdf raises many different types
        raise UnreadableFile("broken", str(error)) from error
    return "\n".join(ocr.image_to_text(picture) for page in pages for picture in page)


def _page_pictures(page) -> list:
    """The big pictures of a page (a scanner may cut a page into strips), top first."""
    pictures = []
    try:
        for item in page.images:
            try:
                pictures.append(item.image)
            except Exception:  # an image format pypdf cannot decode (e.g. JBIG2)
                continue
    except Exception:
        return []
    if not pictures:
        return []
    largest = max(p.width * p.height for p in pictures)
    return [p for p in pictures if p.width * p.height >= largest / 4]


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


# ------------------------------------------------------------------ DOC (Word 97-2003)


def _doc(content: bytes) -> str:
    """Text of an old binary Word file, read through its piece table.

    A .doc file is a small file system (OLE compound file) holding a
    "WordDocument" stream with the characters and a "0Table"/"1Table" stream
    that says where each piece of text is and how it is encoded.
    """
    if content[:4] == b"PK\x03\x04":  # a .docx saved with the wrong extension
        return _docx(content)
    if content[:5] == b"{\\rtf":  # an RTF saved as .doc
        return _rtf(content)
    try:
        streams = _ole_streams(content)
        word = streams["WordDocument"]
        flags = struct.unpack_from("<H", word, 0x0A)[0]
        if flags & 0x0100:  # fEncrypted
            raise UnreadableFile("encrypted")
        table = streams["1Table" if flags & 0x0200 else "0Table"]
        fc_clx, lcb_clx = struct.unpack_from("<II", word, 0x01A2)
        clx = table[fc_clx:fc_clx + lcb_clx]
        text = _doc_pieces(word, clx)
    except UnreadableFile:
        raise
    except Exception as error:
        raise UnreadableFile("broken", str(error)) from error
    return _clean_doc_text(text)


def _doc_pieces(word: bytes, clx: bytes) -> str:
    i = 0
    while i < len(clx) and clx[i] == 0x01:  # Prc: formatting, skipped
        i += 3 + struct.unpack_from("<H", clx, i + 1)[0]
    if i >= len(clx) or clx[i] != 0x02:
        raise ValueError("no piece table")
    lcb = struct.unpack_from("<I", clx, i + 1)[0]
    plc = clx[i + 5:i + 5 + lcb]
    n = (lcb - 4) // 12
    cps = struct.unpack_from(f"<{n + 1}I", plc, 0)
    parts = []
    for k in range(n):
        fc = struct.unpack_from("<I", plc, 4 * (n + 1) + 8 * k + 2)[0]
        length = cps[k + 1] - cps[k]
        if fc & 0x40000000:  # 8-bit text (Windows-1252)
            start = (fc & 0x3FFFFFFF) // 2
            parts.append(word[start:start + length].decode("cp1252", errors="replace"))
        else:
            parts.append(word[fc:fc + 2 * length].decode("utf-16-le", errors="replace"))
    return "".join(parts)


def _clean_doc_text(text: str) -> str:
    # Field codes: keep what a field shows, drop its instruction (HYPERLINK "mailto:...").
    text = re.sub(r"\x13[^\x13\x14\x15]*\x14", "", text)
    text = re.sub(r"\x13[^\x13\x14\x15]*\x15", "", text)
    text = text.replace("\x15", "")
    # Tables: every cell ends with \x07 and so does every row.
    text = text.replace("\x07\r\x07", "\x07\x07").replace("\x07\x07", "\n").replace("\x07", " | ")
    text = re.sub(r"([:：]) \| ", r"\1 ", text)  # "Name: | Ann" -> "Name: Ann"
    text = text.replace("\r", "\n").replace("\x0b", "\n").replace("\x0c", "\n")
    text = re.sub(r"[\x00-\x08\x0e-\x1f]", "", text)
    return text


def _ole_streams(data: bytes) -> dict[str, bytes]:
    """The streams of an OLE compound file, by name."""
    if data[:8] != b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        raise ValueError("not a Word 97-2003 file")
    sector = 1 << struct.unpack_from("<H", data, 0x1E)[0]
    mini_sector = 1 << struct.unpack_from("<H", data, 0x20)[0]
    first_dir, = struct.unpack_from("<I", data, 0x30)
    cutoff, first_minifat, n_minifat, first_difat, n_difat = struct.unpack_from("<IIIII", data, 0x38)

    def at(sec: int) -> bytes:
        start = (sec + 1) * sector
        return data[start:start + sector]

    difat = [x for x in struct.unpack_from("<109I", data, 0x4C) if x < 0xFFFFFFFA]
    sec = first_difat
    for _ in range(n_difat):
        if sec >= 0xFFFFFFFA:
            break
        entries = struct.unpack(f"<{sector // 4}I", at(sec))
        difat += [x for x in entries[:-1] if x < 0xFFFFFFFA]
        sec = entries[-1]
    fat: list[int] = []
    for sec in difat:
        fat += struct.unpack(f"<{sector // 4}I", at(sec))

    def chain(start: int, table: list[int], limit: int) -> list[int]:
        out, sec = [], start
        while sec < 0xFFFFFFFA and len(out) < limit:
            out.append(sec)
            sec = table[sec] if sec < len(table) else 0xFFFFFFFE
        return out

    limit = len(data) // sector + 1
    directory = b"".join(at(s) for s in chain(first_dir, fat, limit))
    entries = []
    for off in range(0, len(directory) - 127, 128):
        name_len = struct.unpack_from("<H", directory, off + 0x40)[0]
        name = directory[off:off + max(name_len - 2, 0)].decode("utf-16-le", errors="ignore")
        kind = directory[off + 0x42]
        start, size = struct.unpack_from("<IQ", directory, off + 0x74)
        entries.append((name, kind, start, size))
    root = next(e for e in entries if e[1] == 5)
    mini_stream = b"".join(at(s) for s in chain(root[2], fat, limit))[:root[3]]
    minifat: list[int] = []
    for sec in chain(first_minifat, fat, limit)[:n_minifat]:
        minifat += struct.unpack(f"<{sector // 4}I", at(sec))

    streams = {}
    for name, kind, start, size in entries:
        if kind != 2:
            continue
        if size < cutoff:
            pieces = chain(start, minifat, len(mini_stream) // mini_sector + 1)
            body = b"".join(mini_stream[s * mini_sector:(s + 1) * mini_sector] for s in pieces)
        else:
            body = b"".join(at(s) for s in chain(start, fat, limit))
        streams[name] = body[:size]
    return streams


# ------------------------------------------------------------------ ODT


_ODF_TEXT = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
_ODF_TABLE = "urn:oasis:names:tc:opendocument:xmlns:table:1.0"
_ODF_STYLE = "urn:oasis:names:tc:opendocument:xmlns:style:1.0"
_ODF_OFFICE = "urn:oasis:names:tc:opendocument:xmlns:office:1.0"


def _odt(content: bytes) -> str:
    try:
        with zipfile.ZipFile(BytesIO(content)) as z:
            body = ElementTree.fromstring(z.read("content.xml"))
            styles = ElementTree.fromstring(z.read("styles.xml")) if "styles.xml" in z.namelist() else None
    except Exception as error:
        raise UnreadableFile("broken", str(error)) from error
    lines: list[str] = []
    if styles is not None:  # page headers first: contacts often live there
        for header in styles.iter(f"{{{_ODF_STYLE}}}header"):
            lines += _odf_lines(header)
    office_text = body.find(f".//{{{_ODF_OFFICE}}}text")
    lines += _odf_lines(office_text if office_text is not None else body)
    return "\n".join(lines)


def _odf_lines(element) -> list[str]:
    lines = []
    for child in element:
        tag = child.tag.rsplit("}", 1)[-1]
        if tag in ("p", "h"):
            lines.append(_odf_text(child))
        elif tag == "table":
            for row in child.iter(f"{{{_ODF_TABLE}}}table-row"):
                cells = []
                for cell in row.findall(f"{{{_ODF_TABLE}}}table-cell"):
                    text = " ".join(" ".join(_odf_lines(cell)).split())
                    if not text:
                        continue
                    if cells and cells[-1].endswith((":", "：")):
                        cells[-1] = f"{cells[-1]} {text}"
                    else:
                        cells.append(text)
                lines.append(" | ".join(cells))
        else:  # lists, sections, frames: look inside
            lines += _odf_lines(child)
    return lines


def _odf_text(element) -> str:
    parts = [element.text or ""]
    for child in element:
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "s":
            parts.append(" " * int(child.get(f"{{{_ODF_TEXT}}}c", "1")))
        elif tag == "tab":
            parts.append(" ")
        elif tag == "line-break":
            parts.append("\n")
        else:
            parts.append(_odf_text(child))
        parts.append(child.tail or "")
    return "".join(parts)


# ------------------------------------------------------------------ HTML


class _HTMLText(HTMLParser):
    BLOCKS = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article",
              "header", "footer", "table", "ul", "ol", "dt", "dd", "title"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip = 0
        self.cell = 0  # inside a table cell, paragraphs are joined with spaces

    def _block(self, tag):
        if tag == "tr" or not self.cell:
            self.parts.append("\n")
        else:
            self.parts.append(" ")

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head"):
            self.skip += 1
        elif tag in ("td", "th"):
            self.cell += 1
            self.parts.append(" | ")
        elif tag in self.BLOCKS:
            self._block(tag)

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head"):
            self.skip = max(0, self.skip - 1)
        elif tag in ("td", "th"):
            self.cell = max(0, self.cell - 1)
        elif tag in self.BLOCKS:
            self._block(tag)

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(" ".join(data.split()) if data.strip() else " ")


def _html(markup: str) -> str:
    parser = _HTMLText()
    parser.feed(markup)
    lines = []
    for line in "".join(parser.parts).split("\n"):
        line = " ".join(line.split()).strip(" |")
        line = re.sub(r"\s*\|\s*(?:\|\s*)+", " | ", line)  # empty cells
        line = re.sub(r"([:：]) \| ", r"\1 ", line)
        if line or (lines and lines[-1]):
            lines.append(line)
    return "\n".join(lines)
