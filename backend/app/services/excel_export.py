"""Fill the official OPS workbook. The template file itself is never overwritten."""

from __future__ import annotations

import os
import sys
from copy import copy
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.workbook import Workbook

from app.config import BACKEND_ROOT
from app.fields import COLUMNS, HEADERS

_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
TEMPLATE_NAME = "SAMPLE.xlsx"


def _blank(value) -> bool:
    return value is None or value == ""


def row_has_values(row: dict) -> bool:
    return any(not _blank(row.get(column.key)) for column in COLUMNS)


def template_path() -> Path:
    """Return the stored OPS template. Replace that file to adopt a newer OPS download."""
    override = os.environ.get("OPS_TEMPLATE", "").strip()
    candidates: list[Path] = []
    if override:
        candidates.append(Path(override))
    if getattr(sys, "frozen", False):
        meipass = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
        candidates.append(meipass / "templates" / TEMPLATE_NAME)
        candidates.append(Path(sys.executable).resolve().parent / "templates" / TEMPLATE_NAME)
    candidates.append(BACKEND_ROOT / "templates" / TEMPLATE_NAME)
    for path in candidates:
        if path.is_file():
            return path
    raise FileNotFoundError(
        "The OPS Excel template was not found. Place the official file at backend/templates/SAMPLE.xlsx."
    )


def _as_date(value) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _ops_date(value) -> str:
    parsed = _as_date(value)
    return f"{parsed.day:02d}-{_MONTHS[parsed.month - 1]}-{parsed.year}"


def _cell_value(column, value, number_format: str):
    """Keep the template's number format, and store the value in a matching type."""
    if _blank(value):
        return None
    if column.kind == "date":
        return _ops_date(value) if number_format == "@" else _as_date(value)
    if number_format == "@":
        if column.kind == "money":
            return f"{Decimal(str(value)).quantize(Decimal('0.01'))}"
        if column.kind == "int":
            return str(int(value))
        return str(value)
    if column.kind == "money":
        return float(Decimal(str(value)).quantize(Decimal("0.01")))
    if column.kind == "int":
        return int(value)
    return str(value)


def _copy_row_style(sheet, source_row: int, target_row: int) -> None:
    source_height = sheet.row_dimensions[source_row].height
    if source_height is not None:
        sheet.row_dimensions[target_row].height = source_height
    for column in range(1, len(COLUMNS) + 1):
        source = sheet.cell(source_row, column)
        target = sheet.cell(target_row, column)
        if source.has_style:
            target.font = copy(source.font)
            target.border = copy(source.border)
            target.fill = copy(source.fill)
            target.number_format = source.number_format
            target.protection = copy(source.protection)
            target.alignment = copy(source.alignment)


def _header_problems(sheet) -> list[str]:
    problems: list[str] = []
    headers = [sheet.cell(1, index).value for index in range(1, len(HEADERS) + 1)]
    if headers != list(HEADERS):
        problems.append("The template headers do not match the 41 OPS columns.")
    if sheet.max_column != len(HEADERS):
        problems.append("The template contains columns outside the OPS layout.")
    extra = [sheet.cell(1, index).value for index in range(len(HEADERS) + 1, sheet.max_column + 1)]
    if any(value not in (None, "") for value in extra):
        problems.append("The template contains extra header values.")
    return problems


def load_ops_template() -> Workbook:
    workbook = load_workbook(template_path())
    if len(workbook.worksheets) != 1:
        raise ValueError("The OPS template must contain exactly one worksheet.")
    problems = _header_problems(workbook.worksheets[0])
    if problems:
        raise ValueError(" ".join(problems))
    return workbook


def build_workbook(rows: list[dict]) -> Workbook:
    workbook = load_ops_template()
    sheet = workbook.worksheets[0]
    template_rows = sheet.max_row
    style_row = 2 if template_rows >= 2 else 1

    # Clear leftover template values. Formatting on those cells stays as OPS supplied it.
    for row_index in range(2, template_rows + 1):
        for column_index in range(1, len(COLUMNS) + 1):
            sheet.cell(row_index, column_index).value = None

    kept = [row for row in rows if row_has_values(row)]
    for offset, row in enumerate(kept):
        row_index = offset + 2
        if row_index > template_rows:
            _copy_row_style(sheet, style_row, row_index)
        for column_index, column in enumerate(COLUMNS, start=1):
            cell = sheet.cell(row_index, column_index)
            cell.value = _cell_value(column, row.get(column.key), cell.number_format)

    problems = ops_workbook_problems(workbook)
    if problems:
        raise ValueError(" ".join(problems))
    return workbook


def ops_workbook_problems(workbook_or_sheet) -> list[str]:
    """Confirm the filled file still matches the OPS template structure."""
    workbook = workbook_or_sheet if hasattr(workbook_or_sheet, "worksheets") else workbook_or_sheet.parent
    sheet = workbook.worksheets[0]
    problems = _header_problems(sheet)
    if len(workbook.worksheets) != 1:
        problems.append("The export contains an unexpected worksheet.")
    template = load_workbook(template_path())
    original = template.worksheets[0]
    if sheet.title != original.title:
        problems.append("The worksheet name no longer matches the OPS template.")
    if sheet.freeze_panes != original.freeze_panes:
        problems.append("The frozen header row no longer matches the OPS template.")
    for letter, dimension in original.column_dimensions.items():
        if sheet.column_dimensions[letter].width != dimension.width:
            problems.append(f"Column {letter} width no longer matches the OPS template.")
            break
    if sheet.row_dimensions[1].height != original.row_dimensions[1].height:
        problems.append("The header row height no longer matches the OPS template.")
    for index in range(1, len(HEADERS) + 1):
        if sheet.cell(1, index).number_format != original.cell(1, index).number_format:
            problems.append("A header number format no longer matches the OPS template.")
            break

    kind_by_header = {column.header: column.kind for column in COLUMNS}
    last_data = 1
    for row_index in range(2, sheet.max_row + 1):
        if any(sheet.cell(row_index, column).value not in (None, "") for column in range(1, len(HEADERS) + 1)):
            last_data = row_index
    for row_index in range(2, last_data + 1):
        for column_index, header in enumerate(HEADERS, start=1):
            cell = sheet.cell(row_index, column_index)
            if cell.value is None:
                continue
            kind = kind_by_header[header]
            if cell.number_format == "@" and not isinstance(cell.value, str):
                problems.append(f"{header} must stay text to match the OPS template.")
            elif kind == "money" and cell.number_format != "@" and not isinstance(cell.value, (int, float)):
                problems.append(f"{header} must be a number.")
            elif kind == "int" and cell.number_format != "@" and not isinstance(cell.value, int):
                problems.append(f"{header} must be a whole number.")
            elif kind == "date" and cell.number_format != "@" and not isinstance(cell.value, date):
                problems.append(f"{header} must be a date.")
    return problems


def workbook_bytes(rows: list[dict]) -> bytes:
    workbook = build_workbook(rows)
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
