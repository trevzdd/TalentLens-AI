"""Files for download (CSV and Excel) that are safe to open in a spreadsheet.

CV text comes from applicants, so a "name" such as ``=HYPERLINK(...)`` must
never run as a formula on the recruiter's computer.
"""
from __future__ import annotations

import io
import re

import pandas as pd
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

# Plain numbers and phone numbers ("+49 170 1234567", "-5") are harmless.
_HARMLESS_SIGNED = re.compile(r"^[+-][\d\s().+-]*$")
_SHEET_BAD = re.compile(r"[\[\]:*?/\\]")


def safe_cell(value):
    """Text that a spreadsheet will show as text, never run as a formula."""
    if not isinstance(value, str) or not value:
        return value
    first = value[0]
    if first in "=@\t\r" or (first in "+-" and not _HARMLESS_SIGNED.match(value)):
        return "'" + value
    return value


def csv_bytes(df: pd.DataFrame) -> bytes:
    """CSV that Excel opens correctly in any language (UTF-8 with BOM)."""
    return df.apply(lambda column: column.map(safe_cell)).to_csv(index=False).encode("utf-8-sig")


def _sheet_title(name: str, used: set[str]) -> str:
    base = _SHEET_BAD.sub(" ", str(name)).strip()[:31] or "Sheet"
    title, n = base, 2
    while title.casefold() in used:
        suffix = f" ({n})"
        title, n = base[: 31 - len(suffix)] + suffix, n + 1
    used.add(title.casefold())
    return title


def _plain(value):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if hasattr(value, "item"):  # numpy numbers and booleans
        value = value.item()
    if isinstance(value, str):
        value = ILLEGAL_CHARACTERS_RE.sub("", value)
    return value


def xlsx_bytes(sheets: list[tuple[str, pd.DataFrame]], rtl: bool = False) -> bytes:
    """An Excel workbook: bold header row, filters, frozen header, sensible widths.

    Every text cell is stored as text, so nothing in it can act as a formula.
    """
    wb = Workbook()
    wb.remove(wb.active)
    used: set[str] = set()
    for name, df in sheets:
        ws = wb.create_sheet(_sheet_title(name, used))
        ws.sheet_view.rightToLeft = rtl
        ws.append([str(c) for c in df.columns])
        for row in df.itertuples(index=False):
            ws.append([_plain(v) for v in row])
        for row in ws.iter_rows():
            for cell in row:
                if isinstance(cell.value, str):
                    cell.data_type = "s"
                cell.alignment = Alignment(vertical="top", wrap_text=True)
        for cell in ws[1]:
            cell.font = Font(bold=True)
        ws.freeze_panes = "A2"
        if len(df.columns) and len(df):
            ws.auto_filter.ref = ws.dimensions
        for i, col in enumerate(df.columns, 1):
            sample = [str(col)] + [str(v) for v in df[col].head(300) if v is not None]
            ws.column_dimensions[get_column_letter(i)].width = min(60, max(6, max(map(len, sample)) + 2))
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
