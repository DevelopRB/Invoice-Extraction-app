from datetime import date
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook

from app.fields import HEADERS
from app.services.excel_export import build_workbook, ops_workbook_problems, row_has_values, template_path


def _cell(sheet, header: str, row: int = 2):
    column = HEADERS.index(header) + 1
    return sheet.cell(row, column)


def _rows():
    return [
        {
            "order_no": "4276859948",
            "order_qty": 1,
            "website_name": "vellichorbindings",
            "purchase_date": date(2026, 12, 10),
            "currency": "GBP",
            "buyer_name": "Thomas Poole",
            "buyer_address1": "2 Saint James Gardens",
            "buyer_city": "Romford",
            "pin_code": "RM65RY",
            "buyer_country": "United Kingdom",
            "recipient_name": "Thomas Poole",
            "recipient_pin_code": "RM65RY",
            "item_code": "OBEW9780143027980",
            "isbn": "9780143027980",
            "item_price": 64.39,
            "shipping_price": 3.66,
            "ship_date": date(2027, 1, 8),
            "purchase_price": 68.05,
        },
        {
            "order_no": "4276859948",
            "order_qty": 1,
            "item_code": "SECOND-ITEM",
            "item_price": 12.5,
            "currency": "GBP",
        },
    ]


def test_workbook_uses_the_ops_columns_and_cell_types():
    rows = _rows()
    assert row_has_values(rows[0])
    assert len(HEADERS) == 41
    assert "PurchasePrice" not in HEADERS
    assert HEADERS[0] == "OrderID"
    assert HEADERS[-1] == "DeliveryDate"
    workbook = build_workbook(rows)
    sheet = workbook.active
    headers = [cell.value for cell in next(sheet.iter_rows(min_row=1, max_row=1))]
    assert headers == list(HEADERS)
    assert sheet.max_column == 41
    assert sheet.title == "Sheet1"
    assert _cell(sheet, "OrderID").value == "4276859948"
    assert _cell(sheet, "ItemCode", 3).value == "SECOND-ITEM"
    assert ops_workbook_problems(sheet) == []

    buffer = BytesIO()
    workbook.save(buffer)
    saved = load_workbook(BytesIO(buffer.getvalue()))
    saved_sheet = saved.active
    assert _cell(saved_sheet, "OrderID").value == "4276859948"
    assert _cell(saved_sheet, "OrderID").number_format == "@"
    assert _cell(saved_sheet, "BuyerPostalCode").value == "RM65RY"
    assert _cell(saved_sheet, "ItemCode").value == "OBEW9780143027980"
    assert _cell(saved_sheet, "ISBNNo").value == "9780143027980"
    assert _cell(saved_sheet, "OrderQty").value == "1"
    assert _cell(saved_sheet, "ItemPrice").value == "64.39"
    assert _cell(saved_sheet, "ShippingPrice").value == 3.66
    assert _cell(saved_sheet, "BuyerEmailID").value is None
    assert _cell(saved_sheet, "VatNo").value is None
    assert _cell(saved_sheet, "DeliveryDate").value is None
    assert _cell(saved_sheet, "PurchaseDate").value == "10-Dec-2026"
    assert _cell(saved_sheet, "ShipDate").value == "08-Jan-2027"
    assert _cell(saved_sheet, "ShipDate").number_format == "@"
    assert _cell(saved_sheet, "ItemPrice", 3).value == "12.50"
    assert saved_sheet["C14"].value is None


def test_export_keeps_the_official_template_structure():
    source = template_path()
    before = sha256(source.read_bytes()).hexdigest()
    original = load_workbook(source)
    original_sheet = original.active
    filled = build_workbook(_rows())
    sheet = filled.active

    assert sheet.title == original_sheet.title
    assert filled.sheetnames == original.sheetnames
    assert [cell.value for cell in sheet[1]][:41] == [cell.value for cell in original_sheet[1]][:41]
    assert sheet.freeze_panes == original_sheet.freeze_panes
    assert sheet.max_column == 41
    assert sheet.row_dimensions[1].height == original_sheet.row_dimensions[1].height
    for letter, dimension in original_sheet.column_dimensions.items():
        assert sheet.column_dimensions[letter].width == dimension.width
    for column in range(1, 42):
        assert sheet.cell(1, column).number_format == original_sheet.cell(1, column).number_format
        assert sheet.cell(2, column).number_format == original_sheet.cell(2, column).number_format
        assert sheet.cell(2, column).fill.fgColor.rgb == original_sheet.cell(2, column).fill.fgColor.rgb
    assert sha256(source.read_bytes()).hexdigest() == before
    assert Path(source).name == "SAMPLE.xlsx"
