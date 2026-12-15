"""Excel workbook in the 41-column OPS upload layout."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.fields import COLUMNS, FORCE_TEXT_KEYS, HEADERS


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
    for index, column in enumerate(COLUMNS, start=1):
        letter = get_column_letter(index)
        sheet.column_dimensions[letter].width = 22 if column.kind == "text" else 16
    problems = ops_workbook_problems(sheet)
    if problems:
        raise ValueError(" ".join(problems))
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


def ops_workbook_problems(sheet) -> list[str]:
    """Confirm the sheet can be uploaded to OPS without a column mismatch."""
    problems: list[str] = []
    headers = [cell.value for cell in next(sheet.iter_rows(min_row=1, max_row=1))]
    if len(headers) != 41 or tuple(headers) != HEADERS:
        problems.append("The workbook does not contain the 41 OPS columns in the required order.")
        return problems
    if sheet.max_column != 41:
        problems.append("The workbook contains columns outside the OPS template.")
    kind_by_header = {column.header: column.kind for column in COLUMNS}
    text_keys = {COLUMNS[index].header for index, column in enumerate(COLUMNS) if column.key in FORCE_TEXT_KEYS}
    for row in sheet.iter_rows(min_row=2, max_row=sheet.max_row):
        for cell in row:
            header = headers[cell.column - 1]
            if cell.value is None:
                continue
            kind = kind_by_header[header]
            if kind == "money" and not isinstance(cell.value, (int, float)):
                problems.append(f"{header} must be a number.")
            elif kind == "int" and not isinstance(cell.value, int):
                problems.append(f"{header} must be a whole number.")
            elif kind == "date" and not isinstance(cell.value, date):
                problems.append(f"{header} must be a date.")
            elif header in text_keys and cell.number_format != "@":
                problems.append(f"{header} must stay stored as text.")
    return problems


def workbook_bytes(rows: list[dict]) -> bytes:
    workbook = build_workbook(rows)
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
