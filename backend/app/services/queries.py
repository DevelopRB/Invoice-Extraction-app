"""Read models for the review table, history, and Excel export."""

from __future__ import annotations

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.extraction.validate import validate_extraction
from app.fields import ITEM_KEYS, ORDER_KEYS
from app.models import Batch, ExtractedOrder, ExportFile, Invoice, InvoicePage, OrderItem
from app.services.records import _item_dict, _order_dict, as_money

_SORTS = {
    "order_no": ExtractedOrder.order_no,
    "order_qty": ExtractedOrder.order_qty,
    "website_name": ExtractedOrder.website_name,
    "purchase_date": ExtractedOrder.purchase_date,
    "buyer_name": ExtractedOrder.buyer_name,
    "buyer_country": ExtractedOrder.buyer_country,
    "buyer_state": ExtractedOrder.buyer_state,
    "buyer_city": ExtractedOrder.buyer_city,
    "buyer_address": ExtractedOrder.buyer_address,
    "pin_code": ExtractedOrder.pin_code,
    "currency": ExtractedOrder.currency,
    "order_item_id": OrderItem.order_item_id,
    "item_code": OrderItem.item_code,
    "isbn": OrderItem.isbn,
    "qty": OrderItem.qty,
    "item_price": OrderItem.item_price,
    "shipping_price": ExtractedOrder.shipping_price,
    "ship_date": ExtractedOrder.ship_date,
    "delivery_date": ExtractedOrder.delivery_date,
    "purchase_price": ExtractedOrder.purchase_price,
    "purchase_currency": ExtractedOrder.purchase_currency,
    "filename": Invoice.original_filename,
    "status": InvoicePage.extraction_status,
}


def _filters(
    *,
    q: str | None,
    status: str | None,
    statuses: list[str] | None,
    batch_id: int | None,
    invoice_id: int | None,
    include_duplicates: bool,
):
    clauses = []
    if batch_id is not None:
        clauses.append(Invoice.batch_id == batch_id)
    if invoice_id is not None:
        clauses.append(Invoice.id == invoice_id)
    if status:
        clauses.append(InvoicePage.extraction_status == status)
    elif statuses:
        clauses.append(InvoicePage.extraction_status.in_(statuses))
    if not include_duplicates:
        clauses.append(InvoicePage.is_duplicate.is_(False))
    if q and q.strip():
        like = f"%{q.strip().replace('%', '')}%"
        clauses.append(
            or_(
                Invoice.original_filename.ilike(like),
                ExtractedOrder.order_no.ilike(like),
                ExtractedOrder.buyer_name.ilike(like),
                ExtractedOrder.website_name.ilike(like),
                ExtractedOrder.pin_code.ilike(like),
                OrderItem.item_code.ilike(like),
                OrderItem.isbn.ilike(like),
                OrderItem.order_item_id.ilike(like),
            )
        )
    return clauses


def _base_select() -> Select:
    return (
        select(OrderItem, ExtractedOrder, InvoicePage, Invoice)
        .join(ExtractedOrder, OrderItem.order_id == ExtractedOrder.id)
        .join(InvoicePage, ExtractedOrder.page_id == InvoicePage.id)
        .join(Invoice, InvoicePage.invoice_id == Invoice.id)
    )


def list_extractions(
    session: Session,
    *,
    q: str | None = None,
    status: str | None = None,
    statuses: list[str] | None = None,
    batch_id: int | None = None,
    invoice_id: int | None = None,
    include_duplicates: bool = True,
    sort: str = "upload_date",
    direction: str = "desc",
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[dict], int]:
    clauses = _filters(
        q=q,
        status=status,
        statuses=statuses,
        batch_id=batch_id,
        invoice_id=invoice_id,
        include_duplicates=include_duplicates,
    )
    count_stmt = (
        select(func.count(OrderItem.id))
        .join(ExtractedOrder, OrderItem.order_id == ExtractedOrder.id)
        .join(InvoicePage, ExtractedOrder.page_id == InvoicePage.id)
        .join(Invoice, InvoicePage.invoice_id == Invoice.id)
    )
    stmt = _base_select()
    if clauses:
        count_stmt = count_stmt.where(*clauses)
        stmt = stmt.where(*clauses)
    total = session.scalar(count_stmt) or 0
    if sort == "upload_date":
        primary = Invoice.upload_date
    else:
        primary = _SORTS.get(sort, Invoice.upload_date)
    primary = primary.asc() if direction == "asc" else primary.desc()
    stmt = stmt.order_by(primary, InvoicePage.page_number.asc(), OrderItem.id.asc())
    offset = max(page - 1, 0) * page_size
    rows = session.execute(stmt.offset(offset).limit(page_size)).all()
    return [_row(item, order, page_row, invoice) for item, order, page_row, invoice in rows], total


def export_rows(
    session: Session,
    *,
    q: str | None = None,
    status: str | None = None,
    batch_id: int | None = None,
    invoice_id: int | None = None,
    include_duplicates: bool = True,
) -> list[dict]:
    statuses = None if status else ["success", "completed_with_warnings", "needs_review"]
    clauses = _filters(
        q=q,
        status=status,
        statuses=statuses,
        batch_id=batch_id,
        invoice_id=invoice_id,
        include_duplicates=include_duplicates,
    )
    stmt = _base_select()
    if clauses:
        stmt = stmt.where(*clauses)
    stmt = stmt.order_by(Invoice.upload_date.asc(), Invoice.id.asc(), InvoicePage.page_number.asc(), OrderItem.id.asc())
    return [_row(item, order, page_row, invoice) for item, order, page_row, invoice in session.execute(stmt).all()]


def _row(item: OrderItem, order: ExtractedOrder, page_row: InvoicePage, invoice: Invoice) -> dict:
    checked = validate_extraction(_order_dict(order), [_item_dict(item)], list(order.warnings or []))
    sources = {**(order.sources or {}), **(item.sources or {})}
    payload = {
        "id": item.id,
        "invoice_id": invoice.id,
        "page_id": page_row.id,
        "page_number": page_row.page_number,
        "page_count": invoice.page_count,
        "order_id": order.id,
        "batch_id": invoice.batch_id,
        "filename": invoice.original_filename,
        "extraction_status": page_row.extraction_status,
        "processing_status": page_row.processing_status,
        "is_duplicate": page_row.is_duplicate,
        "duplicate_of_id": page_row.duplicate_of_id,
        "error_message": page_row.error_message,
        "warnings": list(order.warnings or []),
        "uncertain_fields": checked["uncertain_fields"],
        "missing_fields": checked["missing_fields"],
        "sources": sources,
        "manually_edited": item.manually_edited,
    }
    for key in ORDER_KEYS:
        value = getattr(order, key)
        payload[key] = as_money(value) if key in {"shipping_price", "purchase_price"} else value
    for key in ITEM_KEYS:
        value = getattr(item, key)
        payload[key] = as_money(value) if key == "item_price" else value
    payload["purchase_price"] = as_money(order.purchase_price)
    payload["purchase_currency"] = order.purchase_currency
    payload["qty"] = item.qty
    return payload


def list_invoices(
    session: Session,
    *,
    q: str | None = None,
    status: str | None = None,
    batch_id: int | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[Invoice], int]:
    stmt = select(Invoice).options(
        selectinload(Invoice.pages).selectinload(InvoicePage.order).selectinload(ExtractedOrder.items)
    )
    count = select(func.count(Invoice.id))
    if batch_id is not None:
        stmt = stmt.where(Invoice.batch_id == batch_id)
        count = count.where(Invoice.batch_id == batch_id)
    if status:
        matched = or_(
            Invoice.extraction_status == status,
            Invoice.id.in_(select(InvoicePage.invoice_id).where(InvoicePage.extraction_status == status)),
        )
        stmt = stmt.where(matched)
        count = count.where(matched)
    if q and q.strip():
        like = f"%{q.strip().replace('%', '')}%"
        match = or_(
            Invoice.original_filename.ilike(like),
            Invoice.id.in_(
                select(ExtractedOrder.invoice_id).where(
                    or_(
                        ExtractedOrder.order_no.ilike(like),
                        ExtractedOrder.buyer_name.ilike(like),
                        ExtractedOrder.website_name.ilike(like),
                    )
                )
            ),
        )
        stmt = stmt.where(match)
        count = count.where(match)
    total = session.scalar(count) or 0
    offset = max(page - 1, 0) * page_size
    rows = session.scalars(stmt.order_by(Invoice.upload_date.desc()).offset(offset).limit(page_size)).all()
    return list(rows), total


def _page_missing_fields(page: InvoicePage) -> list[str]:
    order = page.order
    if order is None or page.extraction_status in {"failed", "no_invoice"}:
        return []
    checked = validate_extraction(_order_dict(order), [_item_dict(item) for item in order.items], [])
    return checked["missing_fields"]


def page_dict(page: InvoicePage) -> dict:
    order = page.order
    invoice = page.invoice
    return {
        "id": page.id,
        "invoice_id": page.invoice_id,
        "filename": invoice.original_filename if invoice is not None else "",
        "page_number": page.page_number,
        "page_count": invoice.page_count if invoice is not None else page.page_number,
        "processing_status": page.processing_status,
        "extraction_status": page.extraction_status,
        "error_message": page.error_message,
        "order_no": order.order_no if order else "",
        "buyer_name": order.buyer_name if order else "",
        "total_items": len(order.items) if order is not None else 0,
        "is_duplicate": page.is_duplicate,
        "missing_fields": _page_missing_fields(page),
    }


def invoice_dict(invoice: Invoice) -> dict:
    order = next((page.order for page in invoice.pages if page.order is not None), None)
    return {
        "id": invoice.id,
        "batch_id": invoice.batch_id,
        "filename": invoice.original_filename,
        "file_size": invoice.file_size,
        "upload_date": invoice.upload_date,
        "processed_at": invoice.processed_at,
        "processing_status": invoice.processing_status,
        "extraction_status": invoice.extraction_status,
        "total_items": invoice.total_items,
        "error_message": invoice.error_message,
        "text_source": invoice.text_source,
        "page_count": invoice.page_count,
        "is_duplicate": invoice.is_duplicate,
        "duplicate_of_id": invoice.duplicate_of_id,
        "order_no": order.order_no if order else "",
        "buyer_name": order.buyer_name if order else "",
        "warnings": list(order.warnings) if order and order.warnings else [],
        "pages": [page_dict(page) for page in invoice.pages],
    }


def batch_dict(session: Session, batch: Batch) -> dict:
    invoices = list(
        session.scalars(
            select(Invoice)
            .options(selectinload(Invoice.pages).selectinload(InvoicePage.order).selectinload(ExtractedOrder.items))
            .where(Invoice.batch_id == batch.id)
            .order_by(Invoice.id)
        ).all()
    )
    summary = _summarise_batch(batch, invoices)
    pages = [page for invoice in invoices for page in invoice.pages]
    summary["page_count"] = sum(invoice.page_count for invoice in invoices)
    summary["pages_done"] = sum(page.processing_status in {"done", "failed"} for page in pages)
    summary["pages"] = [page_dict(page) for page in pages]
    summary["invoices"] = [
        {
            "id": invoice.id,
            "filename": invoice.original_filename,
            "processing_status": invoice.processing_status,
            "extraction_status": invoice.extraction_status,
            "error_message": invoice.error_message,
            "total_items": invoice.total_items,
            "page_count": invoice.page_count,
        }
        for invoice in invoices
    ]
    return summary


def _summarise_batch(batch: Batch, invoices: list[Invoice]) -> dict:
    processing = [invoice.processing_status for invoice in invoices]
    if any(status in {"pending", "processing"} for status in processing):
        state = "processing"
    elif invoices and all(invoice.extraction_status == "failed" for invoice in invoices):
        state = "failed"
    elif any(invoice.extraction_status == "failed" for invoice in invoices):
        state = "partial"
    elif invoices:
        state = "completed"
    else:
        state = "empty"
    return {
        "id": batch.id,
        "created_at": batch.created_at,
        "status": state,
        "file_count": len(invoices),
        "success_count": sum(invoice.extraction_status == "success" for invoice in invoices),
        "failed_count": sum(invoice.extraction_status == "failed" for invoice in invoices),
        "review_count": sum(
            invoice.extraction_status in {"needs_review", "completed_with_warnings"} for invoice in invoices
        ),
        "pending_count": sum(invoice.processing_status in {"pending", "processing"} for invoice in invoices),
    }


def list_batches(session: Session, limit: int = 20) -> list[dict]:
    batches = session.scalars(select(Batch).order_by(Batch.created_at.desc()).limit(limit)).all()
    return [batch_dict(session, batch) for batch in batches]


def list_exports(session: Session) -> list[ExportFile]:
    return list(session.scalars(select(ExportFile).order_by(ExportFile.created_at.desc()).limit(50)).all())
