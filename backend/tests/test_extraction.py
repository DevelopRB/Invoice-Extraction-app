from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.extraction.engine import extract_invoice
from app.extraction.isbn import isbn13_valid, isbn_from_sku, normalize_isbn
from app.extraction.money import parse_money
from app.extraction.sample_invoice import SAMPLE_LINES, build_text_pdf
from app.extraction.text import PasswordProtectedError, extract_text
import pymupdf


def test_isbn_checksum_and_sku_split():
    assert isbn13_valid("9780143027980")
    assert isbn_from_sku("OBEW9780143027980") == "9780143027980"
    assert isbn_from_sku("ITEM-RED-4421") is None
    assert normalize_isbn("978-0-14-302798-0") == "9780143027980"
    assert isbn_from_sku("ABC9780000000000") is None


def test_money_reads_sterling_and_ignores_bare_order_numbers():
    parsed = parse_money("Order total: £68.05")
    assert parsed is not None
    assert parsed.amount == Decimal("68.05")
    assert parsed.currency == "GBP"
    discount = parse_money("Shop discount: -£7.15")
    assert discount is not None
    assert discount.amount == Decimal("-7.15")
    assert parse_money("4276859948") is None


def test_sample_invoice_matches_expected_values(tmp_path: Path):
    pdf = tmp_path / "vellichor.pdf"
    build_text_pdf(pdf, SAMPLE_LINES)
    outcome = extract_invoice(str(pdf))
    document = extract_text(str(pdf))
    order = outcome.order
    assert outcome.status == "success", {
        "status": outcome.status,
        "warnings": outcome.warnings,
        "uncertain": outcome.uncertain_fields,
        "missing": outcome.missing_fields,
        "order": {k: v for k, v in order.items() if k not in {"confidence", "sources"}},
        "items": outcome.items,
        "text": document.text,
    }
    assert order["order_no"] == "4276859948"
    assert order["order_qty"] == 1
    assert order["website_name"] == "vellichorbindings"
    assert order["purchase_date"] == "2026-12-10"
    assert order["buyer_name"] == "Thomas Poole"
    assert order["buyer_country"] == "United Kingdom"
    assert order["buyer_state"] in ("", None)
    assert order["buyer_city"] == "Romford"
    assert order["buyer_address"] == "2 Saint James Gardens"
    assert order["pin_code"] == "RM65RY"
    assert order["currency"] == "GBP"
    assert order["shipping_price"] == Decimal("3.66")
    assert order["ship_date"] == "2027-01-08"
    assert order["delivery_date"] is None
    assert order["purchase_price"] == Decimal("68.05")
    assert order["purchase_currency"] == "GBP"
    assert "total" in order["sources"]["purchase_price"].lower()
    assert "dispatch" in order["sources"]["ship_date"].lower()
    assert len(outcome.items) == 1
    item = outcome.items[0]
    assert item["item_code"] == "OBEW9780143027980"
    assert item["isbn"] == "9780143027980"
    assert item["qty"] == 1
    assert item["item_price"] == Decimal("64.39")
    assert "subtotal" in item["sources"]["item_price"].lower()
    assert item["order_item_id"] in ("", None)


def test_real_etsy_receipt_matches_expected_values():
    pdf = Path(__file__).resolve().parents[2] / "samples" / "etsy-order-4276859948.pdf"
    outcome = extract_invoice(str(pdf))
    order = outcome.order
    item = outcome.items[0]
    assert outcome.status == "success", (outcome.missing_fields, outcome.uncertain_fields, outcome.warnings, order, item)
    assert order["order_no"] == "4276859948"
    assert order["order_qty"] == 1
    assert order["website_name"] == "vellichorbindings"
    assert order["purchase_date"] == "2026-12-10"
    assert order["buyer_name"] == "Thomas Poole"
    assert order["buyer_country"] == "United Kingdom"
    assert order["buyer_state"] in ("", None)
    assert order["buyer_city"] == "Romford"
    assert order["buyer_address"] == "2 Saint James Gardens"
    assert order["pin_code"] == "RM65RY"
    assert order["currency"] == "GBP"
    assert order["shipping_price"] == Decimal("3.66")
    assert order["ship_date"] == "2027-01-08"
    assert order["delivery_date"] is None
    assert order["purchase_price"] == Decimal("68.05")
    assert order["purchase_currency"] == "GBP"
    assert item["item_code"] == "OBEW9780143027980"
    assert item["isbn"] == "9780143027980"
    assert item["qty"] == 1
    assert item["item_price"] == Decimal("64.39")
    assert "subtotal" in item["sources"]["item_price"].lower()
    assert item["order_item_id"] in ("", None)


def test_item_price_is_blank_when_the_subtotal_is_missing(tmp_path: Path):
    lines = [
        "vellichorbindings",
        "Order #4276859948",
        "Order date: 10 Dec 2026",
        "Ship to",
        "Thomas Poole",
        "2 Saint James Gardens",
        "Romford",
        "RM6 5RY",
        "United Kingdom",
        "SKU: OBEW9780143027980",
        "Quantity: 1",
        "1 x £71.54",
        "Item total: £71.54",
        "Shop discount: -£7.15",
        "Delivery total: £3.66",
        "Order total: £68.05",
        "Scheduled to dispatch by 08 Jan 2027",
    ]
    pdf = tmp_path / "no-subtotal.pdf"
    build_text_pdf(pdf, lines)
    outcome = extract_invoice(str(pdf))
    assert outcome.items[0]["item_price"] is None
    assert outcome.order["purchase_price"] == Decimal("68.05")
    assert outcome.order["shipping_price"] == Decimal("3.66")
    assert outcome.status == "needs_review"
    assert "item_price" in outcome.missing_fields
    assert any("subtotal" in warning.lower() for warning in outcome.warnings)


def test_purchase_price_is_not_taken_from_item_total_when_order_total_is_missing(tmp_path: Path):
    lines = [
        "northwindbooks",
        "Order #100200300",
        "Order date: 02 Jan 2026",
        "Ship to",
        "Jane Doe",
        "10 High Street",
        "Leeds",
        "LS1 4DY",
        "United Kingdom",
        "SKU: PLAIN-CODE-9",
        "Quantity: 1",
        "Price: £10.00",
        "Item total: £10.00",
        "Subtotal: £10.00",
    ]
    pdf = tmp_path / "no-total.pdf"
    build_text_pdf(pdf, lines)
    outcome = extract_invoice(str(pdf))
    assert outcome.order["purchase_price"] is None
    assert outcome.items[0]["item_price"] == Decimal("10.00")
    assert outcome.status == "needs_review"
    assert "purchase_price" in outcome.missing_fields


def test_multi_item_invoice_repeats_order_fields(tmp_path: Path):
    lines = [
        "Website: bookbarn.com",
        "Invoice number: INV-10022",
        "Invoice date: 01 March 2026",
        "Ship to",
        "Alice Nguyen",
        "500 Market Street",
        "Austin, TX 78701",
        "United States",
        "Item code: SKU-RED-1",
        "Order item id: LI-9",
        "Qty: 2",
        "Item price: $15.00",
        "Item code: 9780141036144",
        "Qty: 1",
        "Item price: $12.50",
        "Subtotal: $42.50",
        "Shipping: $5.00",
        "Order total: $47.50",
        "Ship date: 03 March 2026",
        "Delivery date: 10 March 2026",
    ]
    pdf = tmp_path / "multi.pdf"
    build_text_pdf(pdf, lines)
    outcome = extract_invoice(str(pdf))
    assert outcome.status == "success", (outcome.warnings, outcome.uncertain_fields, outcome.missing_fields, outcome.order, outcome.items)
    assert len(outcome.items) == 2
    assert outcome.order["order_no"] == "INV-10022"
    assert outcome.order["order_qty"] == 3
    assert outcome.order["website_name"] == "bookbarn.com"
    assert outcome.order["purchase_date"] == "2026-03-01"
    assert outcome.order["buyer_name"] == "Alice Nguyen"
    assert outcome.order["buyer_city"] == "Austin"
    assert outcome.order["buyer_state"] == "TX"
    assert outcome.order["pin_code"] == "78701"
    assert outcome.order["buyer_country"] == "United States"
    assert outcome.order["purchase_price"] == Decimal("47.50")
    assert outcome.order["purchase_currency"] == "USD"
    assert outcome.order["shipping_price"] == Decimal("5.00")
    assert outcome.order["ship_date"] == "2026-03-03"
    assert outcome.order["delivery_date"] == "2026-03-10"
    assert outcome.items[0]["item_code"] == "SKU-RED-1"
    assert outcome.items[0]["isbn"] in ("", None)
    assert outcome.items[0]["order_item_id"] == "LI-9"
    assert outcome.items[0]["qty"] == 2
    assert outcome.items[0]["item_price"] == Decimal("15.00")
    assert outcome.items[1]["item_code"] == "9780141036144"
    assert outcome.items[1]["isbn"] == "9780141036144"
    assert outcome.items[1]["qty"] == 1


def test_explicit_invalid_isbn_is_not_treated_as_correct(tmp_path: Path):
    lines = [
        "shopnamehere",
        "Order #555666777",
        "Order date: 04 Apr 2026",
        "Ship to",
        "Sam Lee",
        "1 King Road",
        "Bristol",
        "BS1 4ST",
        "United Kingdom",
        "SKU: BOOK-1",
        "ISBN: 9780000000000",
        "Quantity: 1",
        "Price: £8.00",
        "Order total: £8.00",
    ]
    pdf = tmp_path / "bad-isbn.pdf"
    build_text_pdf(pdf, lines)
    outcome = extract_invoice(str(pdf))
    assert outcome.items[0]["isbn"] == "9780000000000"
    assert "isbn" in outcome.uncertain_fields
    assert outcome.status == "needs_review"


def test_password_protected_pdf_fails_cleanly(tmp_path: Path):
    plain = tmp_path / "plain.pdf"
    build_text_pdf(plain, ["Hello"])
    locked = tmp_path / "locked.pdf"
    document = pymupdf.open(plain)
    document.save(locked, encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="owner", user_pw="secret")
    document.close()
    outcome = extract_invoice(str(locked))
    assert outcome.status == "failed"
    assert "password" in (outcome.error_message or "").lower()


def test_corrupt_pdf_fails_cleanly(tmp_path: Path):
    pdf = tmp_path / "corrupt.pdf"
    pdf.write_bytes(b"%PDF-1.4\nthis is not a real pdf")
    outcome = extract_invoice(str(pdf))
    assert outcome.status == "failed"
    assert outcome.error_message
