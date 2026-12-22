from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.database import Base, engine
from app.extraction.sample_invoice import SAMPLE_LINES, build_text_pdf
from app.main import app


@pytest.fixture()
def client(tmp_path):
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as test_client:
        yield test_client


def _pdf(tmp_path, name: str, lines: list[str]) -> bytes:
    path = tmp_path / name
    build_text_pdf(path, lines)
    return path.read_bytes()


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_sample_upload_process_edit_and_export(client, tmp_path):
    data = _pdf(tmp_path, "vellichor.pdf", SAMPLE_LINES)
    upload = client.post(
        "/api/invoices/upload",
        files=[("files", ("vellichor.pdf", data, "application/pdf"))],
    )
    assert upload.status_code == 200, upload.text
    body = upload.json()
    invoice_id = body["invoices"][0]["id"]
    assert body["invoices"][0]["duplicate"] is False

    again = client.post(
        "/api/invoices/upload",
        files=[("files", ("copy.pdf", data, "application/pdf"))],
    )
    assert again.status_code == 200
    assert again.json()["invoices"][0]["duplicate"] is True
    assert again.json()["batch_id"] is None

    processed = client.post("/api/invoices/process", json={"invoice_ids": [invoice_id]})
    assert processed.status_code == 200, processed.text

    rows = client.get("/api/extractions").json()
    assert rows["total"] == 1
    row = rows["items"][0]
    assert row["order_no"] == "4276859948"
    assert row["order_qty"] == 1
    assert row["website_name"] == "vellichorbindings"
    assert row["purchase_date"] == "2026-12-10"
    assert row["buyer_name"] == "Thomas Poole"
    assert row["buyer_country"] == "United Kingdom"
    assert row["buyer_city"] == "Romford"
    assert row["buyer_address1"] == "2 Saint James Gardens"
    assert row["recipient_name"] == "Thomas Poole"
    assert row["pin_code"] == "RM65RY"
    assert row["currency"] == "GBP"
    assert row["item_code"] == "OBEW9780143027980"
    assert row["isbn"] == "9780143027980"
    assert row["qty"] == 1
    assert row["item_price"] == 64.39
    assert row["shipping_price"] == 3.66
    assert row["ship_date"] == "2027-01-08"
    assert row["delivery_date"] is None
    assert row["purchase_price"] == 68.05
    assert row["purchase_currency"] == "GBP"
    assert row["extraction_status"] == "completed_with_warnings"
    assert row["buyer_state"] == ""

    edited = client.put(f"/api/extractions/{row['id']}", json={"buyer_city": "Hornchurch"})
    assert edited.status_code == 200, edited.text
    assert edited.json()["buyer_city"] == "Hornchurch"
    assert edited.json()["sources"]["buyer_city"] == "manual"

    exported = client.get("/api/export/excel")
    assert exported.status_code == 200
    sheet = load_workbook(BytesIO(exported.content)).active
    headers = [cell.value for cell in next(sheet.iter_rows(min_row=1, max_row=1))]
    assert headers[0] == "OrderID"
    assert len(headers) == 41
    assert "PurchasePrice" not in headers
    assert sheet.cell(2, 1).value == "4276859948"
    assert sheet.cell(3, 1).value is None
    assert sheet.cell(2, headers.index("BuyerCity") + 1).value == "Hornchurch"
    assert sheet.cell(2, headers.index("ItemPrice") + 1).value == "64.39"
    assert sheet.cell(2, headers.index("ISBNNo") + 1).value == "9780143027980"

    stats = client.get("/api/stats").json()
    assert stats["needs_review"] == 1
    assert stats["total_processed"] == 1

    history = client.get("/api/exports").json()
    assert history["items"][0]["row_count"] == 1
    download = client.get(f"/api/exports/{history['items'][0]['id']}")
    assert download.status_code == 200


def test_partial_batch_keeps_the_good_invoice(client, tmp_path):
    good = _pdf(tmp_path, "good.pdf", SAMPLE_LINES)
    bad = b"%PDF-1.4\nnot a real document"
    upload = client.post(
        "/api/invoices/upload",
        files=[
            ("files", ("good.pdf", good, "application/pdf")),
            ("files", ("bad.pdf", bad, "application/pdf")),
            ("files", ("notes.txt", b"hello", "text/plain")),
        ],
    )
    assert upload.status_code == 200, upload.text
    body = upload.json()
    assert len(body["rejected"]) == 1
    ids = [item["id"] for item in body["invoices"]]
    processed = client.post("/api/invoices/process", json={"batch_id": body["batch_id"]})
    assert processed.status_code == 200
    invoices = client.get("/api/invoices").json()["items"]
    by_name = {item["filename"]: item for item in invoices}
    assert by_name["good.pdf"]["extraction_status"] == "completed_with_warnings"
    assert by_name["bad.pdf"]["extraction_status"] == "failed"
    rows = client.get("/api/extractions").json()
    assert rows["total"] == 1
    assert rows["items"][0]["order_no"] == "4276859948"
    assert ids


def test_non_pdf_is_rejected(client):
    response = client.post(
        "/api/invoices/upload",
        files=[("files", ("notes.txt", b"hello", "text/plain"))],
    )
    assert response.status_code == 400
