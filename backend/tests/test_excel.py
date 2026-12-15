from datetime import date
from io import BytesIO

from openpyxl import load_workbook

from app.fields import HEADERS
from app.services.excel_export import build_workbook, ops_workbook_problems, row_has_values


def _cell(sheet, header: str, row: int = 2):
    column = HEADERS.index(header) + 1
    return sheet.cell(row, column)


def test_workbook_uses_the_ops_columns_and_cell_types():
    rows = [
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
    assert sheet.max_row == 3
    assert ops_workbook_problems(sheet) == []

    buffer = BytesIO()
    workbook.save(buffer)
    saved = load_workbook(BytesIO(buffer.getvalue()))
    saved_sheet = saved.active
    assert _cell(saved_sheet, "OrderID").value == "4276859948"
    assert _cell(saved_sheet, "OrderID").number_format == "@"
    assert _cell(saved_sheet, "BuyerPostalCode").value == "RM65RY"
    assert _cell(saved_sheet, "BuyerPostalCode").number_format == "@"
    assert _cell(saved_sheet, "ItemCode").number_format == "@"
    assert _cell(saved_sheet, "ISBNNo").value == "9780143027980"
    assert _cell(saved_sheet, "ISBNNo").number_format == "@"
    assert _cell(saved_sheet, "OrderQty").value == 1
    assert _cell(saved_sheet, "ItemPrice").value == 64.39
    assert _cell(saved_sheet, "ShippingPrice").value == 3.66
    assert _cell(saved_sheet, "BuyerEmailID").value is None
    assert _cell(saved_sheet, "VatNo").value is None
    assert _cell(saved_sheet, "DeliveryDate").value is None
    purchase = _cell(saved_sheet, "PurchaseDate").value
    assert (purchase.year, purchase.month, purchase.day) == (2026, 12, 10)
    assert _cell(saved_sheet, "ShipDate").number_format == "DD MMM YYYY"
    assert _cell(saved_sheet, "ItemCode", 3).value == "SECOND-ITEM"
    assert _cell(saved_sheet, "ItemPrice", 3).value == 12.5
