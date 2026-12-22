"""REST API for upload, review, history, and Excel export."""

from __future__ import annotations

import secrets
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.config import get_settings
from app.database import get_db
from app.extraction.sample_invoice import write_sample
from app.extraction.text import render_page_pdf, resolve_tesseract_cmd
from app.models import ExportFile, ExtractedOrder, Invoice, InvoicePage, OrderItem
from app.schemas import ExtractionUpdate, ProcessRequest, SettingsUpdate
from app.services.processor import enqueue
from app.services.queries import (
    batch_dict,
    export_rows,
    invoice_dict,
    list_batches,
    list_exports,
    list_extractions,
    list_invoices,
)
from app.services.records import accept_uncertain, apply_update, revalidate, rollup_file
from app.services.settings_store import get_settings_dict, save_settings
from app.services.excel_export import workbook_bytes
from app.services.storage import export_root, remove_stored, stored_pdf_path
from app.services.uploads import accept_uploads

api = APIRouter(prefix="/api")
public = APIRouter()


def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    expected = get_settings().api_key
    if not expected:
        return
    if not x_api_key or not secrets.compare_digest(x_api_key, expected):
        raise HTTPException(status_code=401, detail="Unauthorized")


protected = APIRouter(dependencies=[Depends(require_api_key)])


def _page_args(page: int, page_size: int) -> tuple[int, int]:
    return max(page, 1), min(max(page_size, 1), 100)


@public.get("/health")
def health(db: Session = Depends(get_db)):
    database = "ok"
    try:
        db.execute(select(func.count(Invoice.id)))
    except Exception:
        database = "error"
    return {
        "status": "ok" if database == "ok" else "degraded",
        "database": database,
        "ocr": "available" if resolve_tesseract_cmd(get_settings().tesseract_cmd) else "unavailable",
        "auth_required": bool(get_settings().api_key),
        "version": "1.0.6",
    }


@protected.post("/invoices/upload")
async def upload_invoices(files: list[UploadFile] = File(...), db: Session = Depends(get_db)):
    payload: list[tuple[str, bytes]] = []
    for upload in files:
        payload.append((upload.filename or "invoice.pdf", await upload.read()))
    try:
        body, _ids = accept_uploads(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return body


@protected.post("/invoices/process")
def process_invoices(body: ProcessRequest, db: Session = Depends(get_db)):
    if not body.invoice_ids and body.batch_id is None:
        raise HTTPException(status_code=400, detail="Provide invoice ids or a batch id.")
    stmt = select(Invoice)
    if body.invoice_ids:
        stmt = stmt.where(Invoice.id.in_(body.invoice_ids))
    if body.batch_id is not None:
        stmt = stmt.where(Invoice.batch_id == body.batch_id)
    invoices = list(db.scalars(stmt).all())
    if not invoices:
        raise HTTPException(status_code=404, detail="No invoices matched that request.")
    pending = [invoice for invoice in invoices if invoice.processing_status == "pending"]
    if not pending:
        raise HTTPException(status_code=409, detail="Those invoices are already processed. Use reprocess to run them again.")
    for invoice in pending:
        invoice.processing_status = "processing"
        invoice.extraction_status = "pending"
        invoice.error_message = None
    db.commit()
    queued = enqueue([invoice.id for invoice in pending])
    status = "completed" if get_settings().sync_processing else "processing"
    return {"queued": queued, "status": status}


@protected.post("/samples/load")
def load_sample(db: Session = Depends(get_db)):
    sample = Path(get_settings().sample_pdf)
    sample.parent.mkdir(parents=True, exist_ok=True)
    if not sample.exists():
        write_sample(sample)
    try:
        body, new_ids = accept_uploads(db, [(sample.name, sample.read_bytes())])
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if new_ids:
        for invoice_id in new_ids:
            invoice = db.get(Invoice, invoice_id)
            if invoice is not None:
                invoice.processing_status = "processing"
        db.commit()
        enqueue(new_ids)
    body["status"] = "completed" if get_settings().sync_processing else "processing"
    return body


@protected.get("/invoices")
def get_invoices(
    q: str | None = None,
    status: str | None = None,
    batch_id: int | None = None,
    page: int = 1,
    page_size: int = 25,
    db: Session = Depends(get_db),
):
    page, page_size = _page_args(page, page_size)
    rows, total = list_invoices(db, q=q, status=status, batch_id=batch_id, page=page, page_size=page_size)
    return {"items": [invoice_dict(row) for row in rows], "total": total, "page": page, "page_size": page_size}


@protected.get("/invoices/{invoice_id}")
def get_invoice(invoice_id: int, db: Session = Depends(get_db)):
    invoice = db.scalar(
        select(Invoice)
        .options(selectinload(Invoice.pages).selectinload(InvoicePage.order))
        .where(Invoice.id == invoice_id)
    )
    if invoice is None:
        raise HTTPException(status_code=404, detail="Invoice not found.")
    return invoice_dict(invoice)


@protected.get("/invoices/{invoice_id}/file")
def get_invoice_file(invoice_id: int, page: int | None = None, db: Session = Depends(get_db)):
    invoice = db.get(Invoice, invoice_id)
    if invoice is None:
        raise HTTPException(status_code=404, detail="Invoice not found.")
    path = stored_pdf_path(invoice.stored_name)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Stored PDF is missing.")
    if page is None:
        return FileResponse(
            path,
            media_type="application/pdf",
            filename=invoice.original_filename,
            content_disposition_type="inline",
        )
    try:
        payload = render_page_pdf(str(path), page)
    except IndexError as exc:
        raise HTTPException(status_code=404, detail="That page is not in this PDF.") from exc
    filename = invoice.original_filename
    if filename.lower().endswith(".pdf"):
        filename = f"{filename[:-4]}-page-{page}.pdf"
    return Response(
        content=payload,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )


@protected.delete("/invoices/{invoice_id}")
def delete_invoice(invoice_id: int, db: Session = Depends(get_db)):
    invoice = db.get(Invoice, invoice_id)
    if invoice is None:
        raise HTTPException(status_code=404, detail="Invoice not found.")
    if invoice.processing_status == "processing":
        raise HTTPException(status_code=409, detail="This invoice is still processing.")
    stored = invoice.stored_name
    db.delete(invoice)
    db.commit()
    remove_stored(stored)
    return {"deleted": invoice_id}


@protected.post("/invoices/{invoice_id}/reprocess")
def reprocess_invoice(invoice_id: int, db: Session = Depends(get_db)):
    invoice = db.get(Invoice, invoice_id)
    if invoice is None:
        raise HTTPException(status_code=404, detail="Invoice not found.")
    if invoice.processing_status == "processing":
        raise HTTPException(status_code=409, detail="This invoice is already processing.")
    invoice.processing_status = "processing"
    invoice.extraction_status = "pending"
    invoice.error_message = None
    db.commit()
    queued = enqueue([invoice.id])
    if not queued:
        raise HTTPException(status_code=409, detail="This invoice is already processing.")
    return {"queued": queued, "status": "completed" if get_settings().sync_processing else "processing"}


@protected.get("/extractions")
def get_extractions(
    q: str | None = None,
    status: str | None = None,
    batch_id: int | None = None,
    invoice_id: int | None = None,
    sort: str = "upload_date",
    direction: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = 1,
    page_size: int = 25,
    db: Session = Depends(get_db),
):
    page, page_size = _page_args(page, page_size)
    items, total = list_extractions(
        db,
        q=q,
        status=status,
        batch_id=batch_id,
        invoice_id=invoice_id,
        sort=sort,
        direction=direction,
        page=page,
        page_size=page_size,
    )
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@protected.put("/extractions/{item_id}")
def update_extraction(item_id: int, body: ExtractionUpdate, db: Session = Depends(get_db)):
    item = db.get(OrderItem, item_id)
    if item is None or item.order is None:
        raise HTTPException(status_code=404, detail="Extraction row not found.")
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=400, detail="No fields to update.")
    _ = item.order.items
    apply_update(item.order, item, changes)
    db.commit()
    db.refresh(item)
    rows, _total = list_extractions(db, invoice_id=item.order.invoice_id, page_size=100)
    current = next((row for row in rows if row["id"] == item.id), None)
    return current


@protected.post("/extractions/{item_id}/approve")
def approve_extraction(item_id: int, db: Session = Depends(get_db)):
    item = db.get(OrderItem, item_id)
    if item is None or item.order is None:
        raise HTTPException(status_code=404, detail="Extraction row not found.")
    _ = item.order.items
    accept_uncertain(item.order)
    checked = revalidate(item.order)
    if checked["required_missing"] or checked["uncertain_fields"]:
        db.rollback()
        missing = ", ".join(checked["required_missing"] or checked["uncertain_fields"])
        raise HTTPException(
            status_code=400,
            detail=f"Fill or correct these fields before approving: {missing}.",
        )
    if item.order.page is not None:
        item.order.page.is_duplicate = False
        item.order.page.duplicate_of_id = None
        item.order.page.extraction_status = "success"
    rollup_file(item.order.invoice, finished=True)
    db.commit()
    rows, _total = list_extractions(db, invoice_id=item.order.invoice_id, page_size=100)
    return next((row for row in rows if row["id"] == item.id), {"id": item_id})


@protected.get("/batches")
def get_batches(db: Session = Depends(get_db)):
    return {"items": list_batches(db)}


@protected.get("/batches/{batch_id}")
def get_batch(batch_id: int, db: Session = Depends(get_db)):
    from app.models import Batch

    batch = db.get(Batch, batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail="Batch not found.")
    return batch_dict(db, batch)


@protected.get("/stats")
def stats(db: Session = Depends(get_db)):
    pages = list(
        db.scalars(
            select(InvoicePage)
            .options(
                selectinload(InvoicePage.invoice),
                selectinload(InvoicePage.order).selectinload(ExtractedOrder.items),
            )
            .join(Invoice)
            .order_by(Invoice.upload_date.desc(), InvoicePage.page_number.asc())
        ).all()
    )
    finished = [page for page in pages if page.processing_status in {"done", "failed"}]
    counted = [page for page in finished if page.extraction_status != "no_invoice"]
    successful = sum(page.extraction_status == "success" for page in pages)
    failed = sum(page.extraction_status == "failed" for page in pages)
    review = sum(page.extraction_status in {"needs_review", "completed_with_warnings"} for page in pages)
    pending = sum(page.processing_status in {"pending", "processing"} for page in pages)
    item_counts = [len(page.order.items) for page in counted if page.order is not None and page.extraction_status != "failed"]
    sources: dict[str, int] = {}
    for page in finished:
        if page.text_source:
            sources[page.text_source] = sources.get(page.text_source, 0) + 1
    recent = []
    for page in pages[:8]:
        invoice = page.invoice
        recent.append(
            {
                "id": invoice.id,
                "filename": invoice.original_filename,
                "page_number": page.page_number,
                "page_count": invoice.page_count,
                "extraction_status": page.extraction_status,
                "processing_status": page.processing_status,
                "total_items": len(page.order.items) if page.order is not None else 0,
                "upload_date": invoice.upload_date,
                "processed_at": invoice.processed_at,
                "order_no": page.order.order_no if page.order else "",
            }
        )
    return {
        "total_processed": len(counted),
        "successful": successful,
        "failed": failed,
        "needs_review": review,
        "pending": pending,
        "success_rate": round(((successful + review) / len(counted)) * 100, 1) if counted else 0,
        "average_items": round(sum(item_counts) / len(item_counts), 2) if item_counts else 0,
        "sources": sources,
        "recent": recent,
        "batches": list_batches(db, limit=6),
    }


@protected.get("/export/excel")
def export_excel(
    q: str | None = None,
    status: str | None = None,
    batch_id: int | None = None,
    invoice_id: int | None = None,
    include_duplicates: bool = True,
    db: Session = Depends(get_db),
):
    rows = export_rows(
        db,
        q=q,
        status=status,
        batch_id=batch_id,
        invoice_id=invoice_id,
        include_duplicates=include_duplicates,
    )
    data = workbook_bytes(rows)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    filename = f"invoice-extract-{stamp}.xlsx"
    stored = f"{uuid4().hex}.xlsx"
    (export_root() / stored).write_bytes(data)
    db.add(ExportFile(filename=filename, stored_name=stored, row_count=len(rows), batch_id=batch_id))
    db.commit()
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Row-Count": str(len(rows)),
        },
    )


@protected.get("/exports")
def get_exports(db: Session = Depends(get_db)):
    rows = list_exports(db)
    return {
        "items": [
            {
                "id": row.id,
                "filename": row.filename,
                "created_at": row.created_at,
                "row_count": row.row_count,
                "batch_id": row.batch_id,
            }
            for row in rows
        ]
    }


@protected.get("/exports/{export_id}")
def download_export(export_id: int, db: Session = Depends(get_db)):
    row = db.get(ExportFile, export_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Export not found.")
    path = export_root() / row.stored_name
    if not path.exists():
        raise HTTPException(status_code=404, detail="Export file is missing.")
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=row.filename,
    )


@protected.get("/settings")
def read_settings(db: Session = Depends(get_db)):
    current = get_settings_dict(db)
    current["auth_required"] = bool(get_settings().api_key)
    current["max_upload_mb"] = get_settings().max_upload_mb
    current["max_files"] = get_settings().max_files
    current["ocr_available"] = bool(resolve_tesseract_cmd(get_settings().tesseract_cmd))
    return current


@protected.put("/settings")
def update_settings(body: SettingsUpdate, db: Session = Depends(get_db)):
    saved = save_settings(db, body.model_dump(exclude_unset=True))
    saved["auth_required"] = bool(get_settings().api_key)
    saved["max_upload_mb"] = get_settings().max_upload_mb
    saved["max_files"] = get_settings().max_files
    saved["ocr_available"] = bool(resolve_tesseract_cmd(get_settings().tesseract_cmd))
    return saved


api.include_router(public)
api.include_router(protected)
