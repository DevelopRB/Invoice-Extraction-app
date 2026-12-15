"""Excel workbook with the 21 required columns, in order, and strict cell types."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.fields import COLUMNS, FORCE_TEXT_KEYS


def _blank(value) -> bool:
    return value is None or value == ""


def row_has_values(row: dict) -> bool:
    return any(not _blank(row.get(column.key)) for column in COLUMNS)


def _write_cell(cell, column, value) -> None:
    if _blank(value):
        cell.value = None
        return
    if column.kind == "date":
        if isinstance(value, datetime):
            value = value.date()
        elif isinstance(value, str):
            value = date.fromisoformat(value[:10])
        cell.value = value
        cell.number_format = "DD MMM YYYY"
        return
    if column.kind == "int":
        cell.value = int(value)
        cell.number_format = "0"
        return
    if column.kind == "money":
        cell.value = float(Decimal(str(value)).quantize(Decimal("0.01")))
        cell.number_format = "#,##0.00"
        return
    cell.value = str(value)
    if column.key in FORCE_TEXT_KEYS:
        cell.number_format = "@"


def build_workbook(rows: list[dict]) -> Workbook:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Invoices"
    header_fill = PatternFill("solid", fgColor="1E3F38")
    header_font = Font(bold=True, color="FFFFFF", name="Calibri", size=11)
    thin = Border(
        left=Side(style="thin", color="E6E1D6"),
        right=Side(style="thin", color="E6E1D6"),
        top=Side(style="thin", color="E6E1D6"),
        bottom=Side(style="thin", color="E6E1D6"),
    )
    for index, column in enumerate(COLUMNS, start=1):
        cell = sheet.cell(1, index, column.header)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
    kept = [row for row in rows if row_has_values(row)]
    for row_index, row in enumerate(kept, start=2):
        for col_index, column in enumerate(COLUMNS, start=1):
            cell = sheet.cell(row_index, col_index)
            _write_cell(cell, column, row.get(column.key))
            cell.border = thin
            cell.alignment = Alignment(vertical="center")
    widths = {
        "A": 18, "B": 12, "C": 22, "D": 16, "E": 22, "F": 18, "G": 14, "H": 16,
        "I": 32, "J": 14, "K": 12, "L": 16, "M": 22, "N": 18, "O": 10, "P": 14,
        "Q": 15, "R": 16, "S": 16, "T": 16, "U": 18,
    }
    for letter, width in widths.items():
        sheet.column_dimensions[letter].width = width
    last_row = max(1, sheet.max_row)
    sheet.auto_filter.ref = f"A1:{get_column_letter(len(COLUMNS))}{last_row}"
    sheet.freeze_panes = "A2"
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.fitToPage = True
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    sheet.oddHeader.left.text = "Invoice Data Extractor"
    sheet.oddFooter.right.text = "Page &P of &N"
    return workbook


def workbook_bytes(rows: list[dict]) -> bytes:
    workbook = build_workbook(rows)
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
