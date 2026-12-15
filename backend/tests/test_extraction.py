from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.extraction.address import parse_address_block
from app.extraction.engine import extract_invoice, extract_pages
from app.extraction.isbn import isbn13_valid, isbn_from_sku, normalize_isbn
from app.extraction.money import parse_money
from app.extraction.sample_invoice import SAMPLE_LINES, build_pages, build_text_pdf
from app.extraction.text import PasswordProtectedError, extract_text
import pymupdf


def test_isbn_checksum_and_sku_split():
    assert isbn13_valid("9780143027980")
    assert isbn_from_sku("OBEW9780143027980") == "9780143027980"
    assert isbn_from_sku("KIHB9781841594101") == "9781841594101"
    assert isbn_from_sku("TGBL1111015531211") == "1111015531211"
    assert isbn_from_sku("TGBL0011015531211") == "0011015531211"
    assert isbn_from_sku("ITEM-RED-4421") is None
    assert isbn_from_sku("TGBL1111015531211") != "TGBL1111015531211"
    assert normalize_isbn("978-0-14-302798-0") == "9780143027980"
    assert isbn_from_sku("ABC9780000000000") == "9780000000000"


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
    assert outcome.status == "completed_with_warnings", {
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
    assert outcome.status == "completed_with_warnings", (outcome.missing_fields, outcome.uncertain_fields, outcome.warnings, order, item)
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


def test_item_price_falls_back_to_item_total_when_subtotal_is_missing(tmp_path: Path):
    lines = [
        "vellichorbindings",
        "Order #4281378697",
        "Order date: 10 Dec 2026",
        "Ship to",
        "Thomas Poole",
        "2 Saint James Gardens",
        "Romford",
        "RM6 5RY",
        "United Kingdom",
        "SKU: OBEW9780143027980",
        "Quantity: 1",
        "1 x £63.44",
        "Item total: £63.44",
        "Delivery total: £3.66",
        "Order total: £67.10",
        "Scheduled to dispatch by 08 Jan 2027",
    ]
    pdf = tmp_path / "no-subtotal.pdf"
    build_text_pdf(pdf, lines)
    outcome = extract_invoice(str(pdf))
    assert outcome.items[0]["item_price"] == Decimal("63.44")
    assert "item total" in outcome.items[0]["sources"]["item_price"].lower()
    assert outcome.order["purchase_price"] == Decimal("67.10")
    assert outcome.order["shipping_price"] == Decimal("3.66")
    assert outcome.order["currency"] == "GBP"


def test_item_price_prefers_subtotal_over_item_total(tmp_path: Path):
    lines = [
        "vellichorbindings",
        "Order #4281613257",
        "Order date: 11 Dec 2026",
        "Ship to",
        "Alex Green",
        "18 Elm St",
        "Portland, OR 97236",
        "United States",
        "SKU: BOOK9780140449136",
        "Quantity: 1",
        "1 x £100.00",
        "Item total: £100.00",
        "Shop discount: -£10.00",
        "Subtotal: £90.00",
        "Delivery total: £0.00",
        "Order total: £90.00",
    ]
    pdf = tmp_path / "with-subtotal.pdf"
    build_text_pdf(pdf, lines)
    outcome = extract_invoice(str(pdf))
    assert outcome.items[0]["item_price"] == Decimal("90.00")
    assert "subtotal" in outcome.items[0]["sources"]["item_price"].lower()
    assert outcome.order["purchase_price"] == Decimal("90.00")
    assert outcome.order["currency"] == "GBP"


def test_item_price_is_blank_when_subtotal_and_item_total_are_missing(tmp_path: Path):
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
        "Shop discount: -£7.15",
        "Delivery total: £3.66",
        "Order total: £68.05",
        "Scheduled to dispatch by 08 Jan 2027",
    ]
    pdf = tmp_path / "no-price-summary.pdf"
    build_text_pdf(pdf, lines)
    outcome = extract_invoice(str(pdf))
    assert outcome.items[0]["item_price"] is None
    assert outcome.order["purchase_price"] == Decimal("68.05")
    assert outcome.order["shipping_price"] == Decimal("3.66")
    assert outcome.status == "completed_with_warnings"
    assert "ItemPrice" in outcome.missing_fields
    assert any("itemprice" in warning.lower().replace(" ", "") for warning in outcome.warnings)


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
    assert outcome.status == "completed_with_warnings"
    assert outcome.order["purchase_price"] is None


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
    assert outcome.status == "completed_with_warnings", (outcome.warnings, outcome.uncertain_fields, outcome.missing_fields, outcome.order, outcome.items)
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
    assert outcome.status == "completed_with_warnings"


def test_product_title_joins_main_name_and_edition_lines(tmp_path: Path):
    cases = [
        (
            [
                "The Complete Father Brown Stories by G K Chesteron",
                "[Premium Leather Bound]",
            ],
            "The Complete Father Brown Stories by G K Chesteron [Premium Leather Bound]",
        ),
        (
            [
                "The Gulag Archipelago by Solzhenitsyn, Aleksandr",
                "[Premium Leather Rebound]",
            ],
            "The Gulag Archipelago by Solzhenitsyn, Aleksandr [Premium Leather Rebound]",
        ),
        (
            [
                "Never Let Me Go by Kazuo Ishiguro Rebound Leather",
                "Edition",
            ],
            "Never Let Me Go by Kazuo Ishiguro Rebound Leather Edition",
        ),
        (
            [
                "1462 The Gutenberg Bible Latin Vulgate [Leather Bound",
                "Edition]",
            ],
            "1462 The Gutenberg Bible Latin Vulgate [Leather Bound Edition]",
        ),
    ]
    for index, (title_lines, expected) in enumerate(cases):
        lines = [
            "vellichorbindings",
            f"Order #{4000 + index}",
            "Order date: 13 Dec 2026",
            "Delivery to",
            "Buyer Name",
            "1 Main St",
            "Portland, OR 97236",
            "United States",
            "1 item",
            *title_lines,
            f"SKU: BOOK978014044913{index}",
            "1 x £10.00",
            "Item total: £10.00",
            "Order total: £10.00",
        ]
        pdf = tmp_path / f"title-{index}.pdf"
        build_text_pdf(pdf, lines)
        outcome = extract_invoice(str(pdf))
        assert outcome.items[0]["title"] == expected
        assert outcome.items[0]["item_code"].startswith("BOOK978014044913")


def test_uploaded_four_page_pdf_keeps_full_product_titles():
    pdf = Path(__file__).resolve().parents[1] / "data" / "uploads" / "d1cd976d93984166a70aff31c7301ac3.pdf"
    if not pdf.is_file():
        pytest.skip("uploaded four-page PDF is not present")
    outcomes = extract_pages(str(pdf))
    assert len(outcomes) == 4
    expected = {
        "4281378697": "The Complete Father Brown Stories by G K Chesteron [Premium Leather Bound]",
        "4281613257": "The Gulag Archipelago by Solzhenitsyn, Aleksandr [Premium Leather Rebound]",
        "4281334261": "Never Let Me Go by Kazuo Ishiguro Rebound Leather Edition",
        "4281305965": "1462 The Gutenberg Bible Latin Vulgate [Leather Bound Edition]",
    }
    for outcome in outcomes:
        order_no = outcome.order["order_no"]
        item = outcome.items[0]
        assert item["title"] == expected[order_no], (order_no, item["title"])
        assert item["item_code"]
        assert item["isbn"]
        assert "SKU" not in item["title"]
        assert "1 x" not in item["title"]


def test_city_state_and_postal_code_can_share_a_line():
    cases = [
        (["Jane Doe", "10 Oak St", "LEAVENWORTH, KS 66048-6541", "United States"], "Leavenworth", "KS", "66048-6541"),
        (["Jane Doe", "10 Oak St", "LEAVENWORTH KS 66048-6541", "United States"], "Leavenworth", "KS", "66048-6541"),
        (["Jane Doe", "10 Oak St", "LEAVENWORTH", "KS 66048-6541", "United States"], "Leavenworth", "KS", "66048-6541"),
        (["Jane Doe", "10 Oak St", "MISSISSAUGA, ON L5K2M8", "Canada"], "Mississauga", "ON", "L5K2M8"),
        (["Jane Doe", "10 Oak St", "MISSISSAUGA ON L5K 2M8", "Canada"], "Mississauga", "ON", "L5K2M8"),
        (["Jane Doe", "10 Oak St", "MISSISSAUGA", "ON", "L5K 2M8", "Canada"], "Mississauga", "ON", "L5K2M8"),
        (["Jane Doe", "10 Oak St", "Portland, OR 97236", "United States"], "Portland", "OR", "97236"),
        (["Jane Doe", "10 Oak St", "SWEET HOME, OR 97386", "United States"], "Sweet Home", "OR", "97386"),
        (["Thomas Poole", "2 Saint James Gardens", "Romford", "RM6 5RY", "United Kingdom"], "Romford", "", "RM65RY"),
    ]
    for block, city, state, pin in cases:
        parsed = parse_address_block(block)
        assert (parsed["buyer_city"], parsed["buyer_state"], parsed["pin_code"]) == (city, state, pin), block
        assert parsed["buyer_address1"] == block[1]


def test_four_page_pdf_keeps_state_postal_code_and_isbn_apart(tmp_path: Path):
    pages = [
        [
            "vellichorbindings",
            "Order #4281334261",
            "Order date: 12 Dec 2026",
            "Delivery to",
            "Alex Green",
            "18 Elm St",
            "LEAVENWORTH, KS 66048-6541",
            "United States",
            "The Hobbit",
            "SKU: KIHB9781841594101",
            "1 x £40.00",
            "Subtotal: £40.00",
            "Delivery total: £0.00",
            "Order total: £40.00",
        ],
        [
            "vellichorbindings",
            "Order #4281305965",
            "Order date: 12 Dec 2026",
            "Delivery to",
            "Priya Shah",
            "22 Lakeshore Rd",
            "MISSISSAUGA, ON L5K2M8",
            "Canada",
            "A sample title",
            "SKU: TGBL1111015531211",
            "1 x £30.00",
            "Subtotal: £30.00",
            "Delivery total: £0.00",
            "Order total: £30.00",
        ],
        [
            "vellichorbindings",
            "Order #1001",
            "Order date: 12 Dec 2026",
            "Delivery to",
            "Sam Ortiz",
            "9 Pine Ave",
            "Portland, OR 97236",
            "United States",
            "SKU: BOOK9780140449136",
            "1 x £12.00",
            "Subtotal: £12.00",
            "Order total: £12.00",
        ],
        [
            "vellichorbindings",
            "Order #1002",
            "Order date: 12 Dec 2026",
            "Delivery to",
            "Kim Lane",
            "4 Cedar Rd",
            "SWEET HOME, OR 97386",
            "United States",
            "SKU: BOOK9780140449136",
            "1 x £12.00",
            "Subtotal: £12.00",
            "Order total: £12.00",
        ],
    ]
    pdf = tmp_path / "four-page.pdf"
    build_pages(pdf, pages)
    outcomes = extract_pages(str(pdf))
    assert len(outcomes) == 4
    assert all(outcome.status != "failed" for outcome in outcomes)

    first, second, portland, sweet_home = outcomes
    assert first.order["order_no"] == "4281334261"
    assert first.order["buyer_city"] == "Leavenworth"
    assert first.order["buyer_state"] == "KS"
    assert first.order["pin_code"] == "66048-6541"
    assert first.items[0]["item_code"] == "KIHB9781841594101"
    assert first.items[0]["isbn"] == "9781841594101"

    assert second.order["order_no"] == "4281305965"
    assert second.order["buyer_city"] == "Mississauga"
    assert second.order["buyer_state"] == "ON"
    assert second.order["pin_code"] == "L5K2M8"
    assert second.items[0]["item_code"] == "TGBL1111015531211"
    assert second.items[0]["isbn"] == "1111015531211"
    assert "isbn" not in second.uncertain_fields

    assert portland.order["buyer_city"] == "Portland"
    assert portland.order["buyer_state"] == "OR"
    assert portland.order["pin_code"] == "97236"
    assert sweet_home.order["buyer_city"] == "Sweet Home"
    assert sweet_home.order["buyer_state"] == "OR"
    assert sweet_home.order["pin_code"] == "97386"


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
