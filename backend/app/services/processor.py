"""Process each PDF page on its own so one failure cannot discard the others."""

from __future__ import annotations

import logging
import threading
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.config import get_settings
from app.database import SessionLocal
from app.extraction.engine import ExtractionOutcome, interpret_page
from app.extraction.text import PasswordProtectedError, UnreadablePdfError, extract_text
from app.models import Invoice, InvoicePage, utcnow
from app.services.records import rollup_file, save_page_outcome
from app.services.settings_store import runtime_rules
from app.services.storage import stored_pdf_path

logger = logging.getLogger("invoice_extractor")

_guard = threading.Lock()
_inflight: set[int] = set()
_executor = ThreadPoolExecutor(max_workers=3, thread_name_prefix="invoice")


def enqueue(invoice_ids: list[int]) -> list[int]:
    settings = get_settings()
    queued: list[int] = []
    for invoice_id in invoice_ids:
        with _guard:
            if invoice_id in _inflight:
                continue
            _inflight.add(invoice_id)
        queued.append(invoice_id)
        if settings.sync_processing:
            try:
                run_job(invoice_id)
            finally:
                with _guard:
                    _inflight.discard(invoice_id)
        else:
            _executor.submit(_run_and_release, invoice_id)
    return queued


def _run_and_release(invoice_id: int) -> None:
    try:
        run_job(invoice_id)
    finally:
        with _guard:
            _inflight.discard(invoice_id)


def shutdown_workers() -> None:
    _executor.shutdown(wait=False, cancel_futures=True)


def run_job(invoice_id: int) -> None:
    prepared = _prepare(invoice_id)
    if prepared is None:
        return
    path, rules, ocr_enabled = prepared
    try:
        document = extract_text(
            str(path),
            ocr_enabled=ocr_enabled,
            tesseract_cmd=get_settings().tesseract_cmd,
        )
    except PasswordProtectedError:
        _fail_file(invoice_id, "This PDF is password-protected and was not processed.")
        return
    except UnreadablePdfError:
        _fail_file(invoice_id, "This PDF could not be read. It may be corrupt.")
        return
    except Exception:
        logger.exception("invoice_id=%s could not be opened", invoice_id)
        _fail_file(invoice_id, "The invoice could not be processed.")
        return

    if not _seed_pages(invoice_id, document.page_count, document.source):
        _fail_file(invoice_id, "The invoice pages could not be prepared.")
        return

    for page in document.pages:
        try:
            outcome = interpret_page(
                page.text,
                page.page_number,
                document.page_count,
                page.source,
                [*document.warnings, *page.warnings],
                rules,
            )
        except Exception:
            logger.exception("invoice_id=%s page=%s extraction error", invoice_id, page.page_number)
            outcome = ExtractionOutcome(
                status="failed",
                error_message="This page could not be processed.",
                source=page.source,
                page_count=document.page_count,
                page_number=page.page_number,
            )
        try:
            _save_page(invoice_id, outcome)
        except Exception:
            logger.exception("invoice_id=%s page=%s save error", invoice_id, page.page_number)
            _save_page_failure(invoice_id, page.page_number, "Extracted data for this page could not be saved.")

    _finish(invoice_id)


def _prepare(invoice_id: int):
    session = SessionLocal()
    try:
        invoice = session.get(Invoice, invoice_id)
        if invoice is None:
            return None
        path = stored_pdf_path(invoice.stored_name)
        if not path.exists():
            invoice.processing_status = "failed"
            invoice.extraction_status = "failed"
            invoice.error_message = "The stored PDF could not be found."
            invoice.processed_at = utcnow()
            session.commit()
            return None
        rules, ocr_enabled = runtime_rules(session)
        return path, rules, ocr_enabled
    finally:
        session.close()


def _seed_pages(invoice_id: int, page_count: int, source: str) -> bool:
    session = SessionLocal()
    try:
        invoice = session.scalar(
            select(Invoice).options(selectinload(Invoice.pages)).where(Invoice.id == invoice_id)
        )
        if invoice is None:
            return False
        for existing in list(invoice.pages):
            session.delete(existing)
        session.flush()
        count = page_count or 0
        invoice.page_count = count
        invoice.text_source = source or ""
        invoice.processing_status = "processing"
        invoice.extraction_status = "pending"
        invoice.error_message = None
        invoice.processed_at = None
        for number in range(1, count + 1):
            session.add(
                InvoicePage(
                    invoice_id=invoice.id,
                    page_number=number,
                    processing_status="pending",
                    extraction_status="pending",
                )
            )
        session.commit()
        return True
    except Exception:
        session.rollback()
        logger.exception("invoice_id=%s could not prepare pages", invoice_id)
        return False
    finally:
        session.close()


def _save_page(invoice_id: int, outcome: ExtractionOutcome) -> None:
    session = SessionLocal()
    try:
        page = session.scalar(
            select(InvoicePage)
            .options(selectinload(InvoicePage.order))
            .where(InvoicePage.invoice_id == invoice_id, InvoicePage.page_number == outcome.page_number)
        )
        invoice = session.get(Invoice, invoice_id)
        if page is None or invoice is None:
            return
        if outcome.page_count:
            invoice.page_count = outcome.page_count
        save_page_outcome(session, page, outcome)
        rollup_file(invoice, finished=False)
        session.commit()
        logger.info(
            "invoice_id=%s page=%s status=%s",
            invoice_id,
            outcome.page_number,
            page.extraction_status,
        )
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def _save_page_failure(invoice_id: int, page_number: int, message: str) -> None:
    session = SessionLocal()
    try:
        page = session.scalar(
            select(InvoicePage).where(InvoicePage.invoice_id == invoice_id, InvoicePage.page_number == page_number)
        )
        if page is None:
            return
        page.processing_status = "failed"
        page.extraction_status = "failed"
        page.error_message = message
        session.commit()
    finally:
        session.close()


def _finish(invoice_id: int) -> None:
    session = SessionLocal()
    try:
        invoice = session.scalar(
            select(Invoice).options(selectinload(Invoice.pages).selectinload(InvoicePage.order)).where(Invoice.id == invoice_id)
        )
        if invoice is None:
            return
        invoice.processed_at = utcnow()
        rollup_file(invoice, finished=True)
        session.commit()
    finally:
        session.close()


def _fail_file(invoice_id: int, message: str) -> None:
    session = SessionLocal()
    try:
        invoice = session.scalar(
            select(Invoice).options(selectinload(Invoice.pages)).where(Invoice.id == invoice_id)
        )
        if invoice is None:
            return
        for existing in list(invoice.pages):
            session.delete(existing)
        session.flush()
        session.add(
            InvoicePage(
                invoice_id=invoice.id,
                page_number=1,
                processing_status="failed",
                extraction_status="failed",
                error_message=message,
            )
        )
        invoice.processing_status = "failed"
        invoice.extraction_status = "failed"
        invoice.error_message = message
        invoice.processed_at = utcnow()
        invoice.total_items = 0
        session.commit()
    finally:
        session.close()
