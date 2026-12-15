"""Currency is taken from each invoice and is never converted or guessed."""

from decimal import Decimal
from pathlib import Path

import pytest

from app.extraction.engine import extract_invoice
from app.extraction.money import detect_currency, parse_money
from app.extraction.sample_invoice import build_text_pdf
from app.fields import HEADERS
from app.services.excel_export import build_workbook


def test_money_keeps_ambiguous_symbols_unassigned():
    sterling = parse_money("Order total: £68.05")
    assert sterling is not None
    assert sterling.amount == Decimal("68.05")
    assert sterling.currency == "GBP"

    dollar = parse_money("Order total: $125.50")
    assert dollar is not None
    assert dollar.amount == Decimal("125.50")
    assert dollar.currency is None
    assert dollar.symbol == "$"

    yen = parse_money("¥1250")
    assert yen is not None
    assert yen.amount == Decimal("1250")
    assert yen.currency is None

    rupees = parse_money("₹5,500")
    assert rupees is not None
    assert rupees.amount == Decimal("5500")
    assert rupees.currency == "INR"
    assert parse_money("₹1,50,000").amount == Decimal("150000")
    assert parse_money("4276859948") is None


def test_detect_currency_maps_each_mark_without_guessing():
    assert detect_currency("Order total: £68.05").code == "GBP"
    assert detect_currency("Order total: €89.99").code == "EUR"
    assert detect_currency("Order total: ₹5,500").code == "INR"
    assert detect_currency("Order total: C$40.00").code == "CAD"
    assert detect_currency("Order total: A$55.00").code == "AUD"
    assert detect_currency("Order total: NZ$15.00").code == "NZD"
    assert detect_currency("Order total: CHF 40.00").code == "CHF"
    assert detect_currency("Order total: US$20.00").code == "USD"

    usd = detect_currency("Order total: $125.50\nUnited States")
    assert usd.code == "USD" and not usd.ambiguous
    canada = detect_currency("Order total: $40.00\nCanada")
    assert canada.code == "CAD"
    japan = detect_currency("Order total: ¥1250\nJapan")
    assert japan.code == "JPY"
    named = detect_currency("Prices in Canadian dollars\nOrder total: $10.00")
    assert named.code == "CAD"
    explicit = detect_currency("Currency: USD\nOrder total: $10.00")
    assert explicit.code == "USD"

    bare_dollar = detect_currency("Order total: $125.50")
    assert bare_dollar.ambiguous and bare_dollar.code is None
    assert "USD" in bare_dollar.candidates and "CAD" in bare_dollar.candidates

    bare_yen = detect_currency("Order total: ¥1250")
    assert bare_yen.ambiguous and bare_yen.code is None
    assert "JPY" in bare_yen.candidates and "CNY" in bare_yen.candidates

    conflict = detect_currency("Currency: USD\nOrder total: £10.00")
    assert conflict.ambiguous and conflict.code is None
    egypt = detect_currency("Order total: £10.00\nEgypt")
    assert egypt.ambiguous and egypt.code is None


def _invoice(country: str, price: str, total: str) -> list[str]:
    return [
        "Website: bookbarn.com",
        "Order #100200300",
        "Order date: 02 Jan 2026",
        "Ship to",
        "Jane Doe",
        "10 High Street",
        "Leeds",
        "LS1 4DY",
        country,
        "SKU: BOOK-1",
        "Quantity: 1",
        f"Price: {price}",
        f"Subtotal: {price}",
        f"Order total: {total}",
    ]


@pytest.mark.parametrize(
    ("country", "price", "total", "code", "purchase"),
    [
        ("United Kingdom", "£71.54", "£68.05", "GBP", Decimal("68.05")),
        ("United States", "$100.00", "$125.50", "USD", Decimal("125.50")),
        ("Germany", "€80.00", "€89.99", "EUR", Decimal("89.99")),
        ("India", "₹5,000", "₹5,500", "INR", Decimal("5500.00")),
        ("Canada", "C$30.00", "C$40.00", "CAD", Decimal("40.00")),
        ("Australia", "A$50.00", "A$55.00", "AUD", Decimal("55.00")),
        ("Japan", "¥1000", "¥1250", "JPY", Decimal("1250.00")),
        ("Switzerland", "CHF 30.00", "CHF 40.00", "CHF", Decimal("40.00")),
    ],
)
def test_invoice_currency_comes_from_the_order_total(tmp_path: Path, country, price, total, code, purchase):
    pdf = tmp_path / "invoice.pdf"
    build_text_pdf(pdf, _invoice(country, price, total))
    outcome = extract_invoice(str(pdf))
    assert outcome.status == "success", (
        outcome.missing_fields,
        outcome.uncertain_fields,
        outcome.warnings,
        outcome.order,
    )
    assert outcome.order["currency"] == code
    assert outcome.order["purchase_currency"] == code
    assert outcome.order["purchase_price"] == purchase
    assert "total" in outcome.order["sources"]["purchase_price"].lower()
    assert outcome.items[0]["item_price"] != purchase


@pytest.mark.parametrize(
    ("country", "price", "total", "purchase"),
    [
        ("United Kingdom", "$100.00", "$125.50", Decimal("125.50")),
        ("United Kingdom", "¥1000", "¥1250", Decimal("1250.00")),
    ],
)
def test_ambiguous_currency_is_not_a_successful_extraction(tmp_path: Path, country, price, total, purchase):
    pdf = tmp_path / "ambiguous.pdf"
    build_text_pdf(pdf, _invoice(country, price, total))
    outcome = extract_invoice(str(pdf))
    assert outcome.status == "needs_review"
    assert outcome.order["purchase_price"] == purchase
    assert outcome.order["currency"] in ("", None)
    assert outcome.order["purchase_currency"] in ("", None)
    assert "currency" in outcome.missing_fields
    assert "purchase_currency" in outcome.missing_fields
    assert any("ambiguous" in warning.lower() for warning in outcome.warnings)


def test_workbook_keeps_each_invoice_currency():
    rows = [
        {
            "order_no": "1",
            "order_qty": 1,
            "website_name": "uk-shop",
            "purchase_date": "2026-01-02",
            "buyer_name": "Ada",
            "buyer_country": "United Kingdom",
            "buyer_city": "Leeds",
            "buyer_address": "10 High Street",
            "pin_code": "LS14DY",
            "currency": "GBP",
            "item_code": "BOOK-1",
            "qty": 1,
            "item_price": Decimal("71.54"),
            "purchase_price": Decimal("68.05"),
            "purchase_currency": "GBP",
        },
        {
            "order_no": "2",
            "order_qty": 1,
            "website_name": "us-shop",
            "purchase_date": "2026-01-02",
            "buyer_name": "Grace",
            "buyer_country": "United States",
            "buyer_city": "Austin",
            "buyer_address": "500 Market Street",
            "pin_code": "78701",
            "currency": "USD",
            "item_code": "BOOK-2",
            "qty": 1,
            "item_price": Decimal("100.00"),
            "purchase_price": Decimal("125.50"),
            "purchase_currency": "USD",
        },
    ]
    sheet = build_workbook(rows).active
    headers = [cell.value for cell in next(sheet.iter_rows(min_row=1, max_row=1))]
    assert headers == list(HEADERS)
    assert sheet["K2"].value == "GBP"
    assert sheet["U2"].value == "GBP"
    assert sheet["T2"].value == 68.05
    assert sheet["K3"].value == "USD"
    assert sheet["U3"].value == "USD"
    assert sheet["T3"].value == 125.50
