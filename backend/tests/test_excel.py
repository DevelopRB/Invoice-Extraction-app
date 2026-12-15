from datetime import date
from io import BytesIO

from openpyxl import load_workbook

from app.fields import HEADERS
from app.services.excel_export import build_workbook, row_has_values


def test_workbook_uses_the_required_columns_and_cell_types():
    rows = [
        {
            "order_no": "4276859948",
            "order_qty": 1,
            "website_name": "vellichorbindings",
            "purchase_date": date(2026, 12, 10),
            "buyer_name": "Thomas Poole",
            "buyer_country": "United Kingdom",
            "buyer_state": "",
            "buyer_city": "Romford",
            "buyer_address": "2 Saint James Gardens",
            "pin_code": "RM65RY",
            "currency": "GBP",
            "order_item_id": "",
            "item_code": "OBEW9780143027980",
            "isbn": "9780143027980",
            "qty": 1,
            "item_price": 71.54,
            "shipping_price": 3.66,
            "ship_date": date(2027, 1, 8),
            "delivery_date": None,
            "purchase_price": 68.05,
            "purchase_currency": "GBP",
        },
        {key: "" for key in (
            "order_no", "website_name", "buyer_name", "buyer_country", "buyer_state", "buyer_city",
            "buyer_address", "pin_code", "currency", "order_item_id", "item_code", "isbn", "purchase_currency",
        )},
    ]
    assert row_has_values(rows[0])
    assert not row_has_values(rows[1])
    workbook = build_workbook(rows)
    sheet = workbook.active
    headers = [cell.value for cell in next(sheet.iter_rows(min_row=1, max_row=1))]
    assert headers == list(HEADERS)
    assert sheet.max_row == 2

    buffer = BytesIO()
    workbook.save(buffer)
    saved = load_workbook(BytesIO(buffer.getvalue()))
    saved_sheet = saved.active
    assert saved_sheet["A2"].value == "4276859948"
    assert saved_sheet["A2"].number_format == "@"
    assert saved_sheet["J2"].value == "RM65RY"
    assert saved_sheet["J2"].number_format == "@"
    assert saved_sheet["N2"].value == "9780143027980"
    assert saved_sheet["N2"].number_format == "@"
    assert saved_sheet["M2"].number_format == "@"
    assert saved_sheet["B2"].value == 1
    assert saved_sheet["O2"].value == 1
    assert saved_sheet["P2"].value == 71.54
    assert saved_sheet["T2"].value == 68.05
    purchase = saved_sheet["D2"].value
    assert (purchase.year, purchase.month, purchase.day) == (2026, 12, 10)
    assert saved_sheet["R2"].number_format == "DD MMM YYYY"
    assert saved_sheet["S2"].value is None
    assert saved_sheet["G2"].value is None
