"""Validate and store a batch of PDF uploads."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Batch, Invoice
from app.services.storage import display_filename, is_pdf, remove_stored, sha256, store_pdf


def accept_uploads(session: Session, files: list[tuple[str, bytes]]) -> tuple[dict, list[int]]:
    settings = get_settings()
    if not files:
        raise ValueError("Choose at least one PDF.")
    if len(files) > settings.max_files:
        raise ValueError(f"Upload at most {settings.max_files} PDFs at a time.")

    max_bytes = settings.max_upload_mb * 1024 * 1024
    accepted: list[tuple[str, str, str, int]] = []
    rejected: list[dict] = []
    duplicates: list[Invoice] = []

    for original_name, data in files:
        filename = display_filename(original_name)
        if not is_pdf(data):
            rejected.append({"filename": filename, "reason": "Only PDF files are accepted."})
            continue
        if len(data) > max_bytes:
            rejected.append({"filename": filename, "reason": f"File exceeds the {settings.max_upload_mb} MB limit."})
            continue
        digest = sha256(data)
        existing = session.scalar(select(Invoice).where(Invoice.file_hash == digest))
        if existing is not None:
            duplicates.append(existing)
            continue
        stored_name = store_pdf(data)
        accepted.append((filename, stored_name, digest, len(data)))

    if not accepted and not duplicates:
        reason = rejected[0]["reason"] if len(rejected) == 1 else "No PDF files were accepted."
        raise ValueError(reason)

    batch: Batch | None = None
    new_invoices: list[Invoice] = []
    try:
        if accepted:
            batch = Batch()
            session.add(batch)
            session.flush()
            for filename, stored_name, digest, size in accepted:
                invoice = Invoice(
                    batch_id=batch.id,
                    original_filename=filename,
                    stored_name=stored_name,
                    file_hash=digest,
                    file_size=size,
                    processing_status="pending",
                    extraction_status="pending",
                )
                session.add(invoice)
                new_invoices.append(invoice)
        session.commit()
    except Exception:
        session.rollback()
        for _, stored_name, _, _ in accepted:
            remove_stored(stored_name)
        raise

    briefs = []
    for invoice in new_invoices:
        briefs.append(_brief(invoice, duplicate=False, message=""))
    for invoice in duplicates:
        briefs.append(
            _brief(invoice, duplicate=True, message="This file was already uploaded and was not processed again.")
        )
    return (
        {"batch_id": batch.id if batch else None, "invoices": briefs, "rejected": rejected},
        [invoice.id for invoice in new_invoices],
    )


def _brief(invoice: Invoice, *, duplicate: bool, message: str) -> dict:
    return {
        "id": invoice.id,
        "filename": invoice.original_filename,
        "size": invoice.file_size,
        "duplicate": duplicate,
        "message": message,
        "processing_status": invoice.processing_status,
        "extraction_status": invoice.extraction_status,
        "batch_id": invoice.batch_id,
    }
