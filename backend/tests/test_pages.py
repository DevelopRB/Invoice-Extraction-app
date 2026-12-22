"""A PDF can hold many invoices, one per page."""

from io import BytesIO

import pymupdf
import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.database import Base, engine
from app.extraction.sample_invoice import build_pages
from app.main import app


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as test_client:
        yield test_client


def _lines(order: str, country: str, price: str, total: str) -> list[str]:
    return [
        "Website: bookbarn.com",
        f"Order #{order}",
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


def _upload(client: TestClient, tmp_path, pages: list[list[str]], name: str = "batch.pdf"):
    path = tmp_path / name
    build_pages(path, pages)
    upload = client.post(
        "/api/invoices/upload",
        files=[("files", (name, path.read_bytes(), "application/pdf"))],
    )
    assert upload.status_code == 200, upload.text
    body = upload.json()
    processed = client.post("/api/invoices/process", json={"invoice_ids": [body["invoices"][0]["id"]]})
    assert processed.status_code == 200, processed.text
    return body


def test_each_page_is_its_own_invoice(client, tmp_path):
    body = _upload(
        client,
        tmp_path,
        [
            _lines("100200301", "United Kingdom", "£10.00", "£68.05"),
            _lines("100200302", "United States", "$100.00", "$125.50"),
            _lines("100200303", "Germany", "€80.00", "€89.99"),
        ],
    )
    invoice_id = body["invoices"][0]["id"]
    batch = client.get(f"/api/batches/{body['batch_id']}").json()
    assert batch["page_count"] == 3
    assert batch["pages_done"] == 3
    assert [page["page_number"] for page in batch["pages"]] == [1, 2, 3]
    assert [page["extraction_status"] for page in batch["pages"]] == ["completed_with_warnings", "completed_with_warnings", "completed_with_warnings"]
    assert all(page["filename"] == "batch.pdf" for page in batch["pages"])

    rows = client.get("/api/extractions").json()["items"]
    assert [(row["page_number"], row["order_no"], row["currency"], row["item_price"], row["purchase_price"], row["purchase_currency"]) for row in rows] == [
        (1, "100200301", "GBP", 10.0, 68.05, "GBP"),
        (2, "100200302", "USD", 100.0, 125.50, "USD"),
        (3, "100200303", "EUR", 80.0, 89.99, "EUR"),
    ]
    assert all(row["invoice_id"] == invoice_id and row["filename"] == "batch.pdf" for row in rows)

    exported = client.get("/api/export/excel")
    sheet = load_workbook(BytesIO(exported.content)).active
    headers = [cell.value for cell in next(sheet.iter_rows(min_row=1, max_row=1))]
    assert headers == [
        "OrderID", "OrderQty", "WebSiteName", "PurchaseDate", "Currency", "BuyerName", "BuyerEmailID",
        "BuyerPhoneNo", "BuyerAddress1", "BuyerAddress2", "BuyerAddress3", "BuyerCity", "BuyerState",
        "BuyerPostalCode", "BuyerCountry", "RecipientName", "RecipientAddress1", "RecipientAddress2",
        "RecipientAddress3", "RecipientEmailID", "RecipientPinCode", "RecipientPhoneNo", "RecipientCountry",
        "RecipientState", "RecipientCity", "ItemCode", "OrderItemID", "ISBNNo", "ItemPrice", "Author",
        "Title", "ShippingPrice", "CustomerRemarks", "Field1", "Field2", "Field3", "Field4", "VatType",
        "VatNo", "ShipDate", "DeliveryDate",
    ]
    currency = headers.index("Currency") + 1
    price = headers.index("ItemPrice") + 1
    assert [sheet.cell(row, currency).value for row in (2, 3, 4)] == ["GBP", "USD", "EUR"]
    assert [sheet.cell(row, price).value for row in (2, 3, 4)] == ["10.00", "100.00", "80.00"]
    assert sheet.cell(5, 1).value is None

    preview = client.get(f"/api/invoices/{invoice_id}/file?page=2")
    assert preview.status_code == 200
    assert preview.content.startswith(b"%PDF")
    document = pymupdf.open(stream=preview.content, filetype="pdf")
    assert document.page_count == 1
    assert "100200302" in document[0].get_text()
    document.close()


def test_blank_and_combined_pages_are_flagged(client, tmp_path):
    body = _upload(
        client,
        tmp_path,
        [
            _lines("100200311", "United Kingdom", "£10.00", "£12.00"),
            ["This page has no invoice."],
            [
                *_lines("100200312", "United Kingdom", "£8.00", "£9.00"),
                *_lines("100200313", "United States", "$8.00", "$9.00"),
            ],
            _lines("100200314", "India", "₹5,000", "₹5,500"),
        ],
        name="mixed.pdf",
    )
    pages = client.get(f"/api/batches/{body['batch_id']}").json()["pages"]
    assert [page["extraction_status"] for page in pages] == ["completed_with_warnings", "no_invoice", "completed_with_warnings", "completed_with_warnings"]
    assert "does not contain an invoice" in pages[1]["error_message"]
    assert "multiple invoices" in pages[2]["error_message"].lower()
    assert "100200312" in pages[2]["error_message"]
    assert "100200313" in pages[2]["error_message"]

    orders = [row["order_no"] for row in client.get("/api/extractions").json()["items"]]
    assert orders == ["100200311", "100200314"]
    assert "100200312" not in orders
    assert "100200313" not in orders


def test_duplicate_order_on_another_page_is_not_exported_twice(client, tmp_path):
    body = _upload(
        client,
        tmp_path,
        [
            _lines("100200321", "United Kingdom", "£10.00", "£12.00"),
            _lines("100200321", "United Kingdom", "£10.00", "£12.00"),
        ],
    )
    pages = client.get(f"/api/batches/{body['batch_id']}").json()["pages"]
    assert pages[0]["is_duplicate"] is False
    assert pages[1]["is_duplicate"] is True
    assert pages[1]["extraction_status"] == "completed_with_warnings"
    exported = client.get("/api/export/excel")
    sheet = load_workbook(BytesIO(exported.content)).active
    assert sheet["A2"].value == "100200321"
    assert sheet["A3"].value == "100200321"
    assert sheet["A4"].value is None


def test_one_page_failing_does_not_stop_the_others(client, tmp_path, monkeypatch):
    import app.services.processor as processor

    real = processor.interpret_page

    def flaky(*args, **kwargs):
        page_number = args[1] if len(args) > 1 else kwargs["page_number"]
        if page_number == 2:
            raise RuntimeError("page failed")
        return real(*args, **kwargs)

    monkeypatch.setattr(processor, "interpret_page", flaky)
    body = _upload(
        client,
        tmp_path,
        [
            _lines("100200331", "United Kingdom", "£10.00", "£11.00"),
            _lines("100200332", "United Kingdom", "£10.00", "£11.00"),
            _lines("100200333", "Canada", "C$10.00", "C$14.00"),
        ],
    )
    pages = client.get(f"/api/batches/{body['batch_id']}").json()["pages"]
    assert [page["extraction_status"] for page in pages] == ["completed_with_warnings", "failed", "completed_with_warnings"]
    assert "could not be processed" in pages[1]["error_message"].lower()
    orders = [row["order_no"] for row in client.get("/api/extractions").json()["items"]]
    assert orders == ["100200331", "100200333"]
    assert client.get("/api/extractions").json()["items"][1]["purchase_currency"] == "CAD"
