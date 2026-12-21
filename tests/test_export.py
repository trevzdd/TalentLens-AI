"""Downloads must open safely in Excel: CV text never runs as a formula."""
import io

import openpyxl
import pandas as pd
import pytest

from talentlens.export import csv_bytes, safe_cell, xlsx_bytes


@pytest.mark.parametrize("value, expected", [
    ("=HYPERLINK(\"http://evil\")", "'=HYPERLINK(\"http://evil\")"),
    ("@SUM(A1)", "'@SUM(A1)"),
    ("-2+3+cmd|' /C calc'!A0", "'-2+3+cmd|' /C calc'!A0"),
    ("+cmd|' /C calc'!A0", "'+cmd|' /C calc'!A0"),
    ("\t=1", "'\t=1"),
    ("+49 170 1234567", "+49 170 1234567"),  # phone numbers stay as they are
    ("+998 (90) 123-45-67", "+998 (90) 123-45-67"),
    ("-5", "-5"),
    ("Anna Petrova", "Anna Petrova"),
    ("", ""),
    (12.5, 12.5),
    (None, None),
])
def test_safe_cell(value, expected):
    assert safe_cell(value) == expected


def test_csv_is_safe_and_opens_in_excel():
    df = pd.DataFrame({"name": ["=1+1", "Анна"], "phone": ["+49 170 1234567", ""], "score": [90.5, 80.0]})
    data = csv_bytes(df)
    assert data.startswith(b"\xef\xbb\xbf")  # BOM, so Excel reads UTF-8 correctly
    text = data.decode("utf-8-sig")
    assert "'=1+1" in text and "Анна" in text and "+49 170 1234567" in text


def test_excel_keeps_text_as_text():
    df = pd.DataFrame({
        "name": ["=HYPERLINK(\"http://evil\",\"x\")", "Lena\x07 Schneider"],
        "score": [91.5, 80],
        "ok": [True, False],
    })
    info = pd.DataFrame([("Required skills", "Python, SQL")], columns=["Vacancy", "Data Analyst"])
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes([("Short:list?", df), ("Vacancy", info)], rtl=True)))
    assert wb.sheetnames == ["Short list", "Vacancy"]  # characters Excel forbids are replaced
    ws = wb["Short list"]
    assert [c.value for c in ws[1]] == ["name", "score", "ok"]
    assert ws["A2"].value.startswith("=HYPERLINK") and ws["A2"].data_type == "s"  # text, not a formula
    assert ws["A3"].value == "Lena Schneider"  # control characters from old .doc files are dropped
    assert ws["B2"].value == 91.5 and ws["C2"].value is True
    assert ws.sheet_view.rightToLeft and ws.freeze_panes == "A2" and ws.auto_filter.ref == "A1:C3"
    assert wb["Vacancy"]["B2"].value == "Python, SQL"


def test_excel_sheet_names_are_unique_and_short():
    df = pd.DataFrame({"a": [1]})
    long = "x" * 40
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes([(long, df), (long, df), ("", pd.DataFrame())])))
    assert all(len(name) <= 31 for name in wb.sheetnames)
    assert len(set(wb.sheetnames)) == 3
