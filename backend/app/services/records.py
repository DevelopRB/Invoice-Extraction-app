"""Map parser output and manual edits onto invoice rows."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.extraction.engine import ExtractionOutcome
from app.extraction.validate import validate_extraction
from app.fields import COLUMN_BY_KEY, ITEM_KEYS, ORDER_KEYS
from app.models import ExtractedOrder, Invoice, InvoicePage, OrderItem, utcnow

_MONEY = {"item_price", "shipping_price", "purchase_price"}
_INTS = {"order_qty", "qty"}
_DATES = {"purchase_date", "ship_date", "delivery_date"}


def _blank(value) -> bool:
    return value is None or value == ""


def as_money(value) -> float | None:
    if _blank(value):
        return None
    return float(Decimal(str(value)).quantize(Decimal("0.01")))


def as_int(value) -> int | None:
    if _blank(value):
        return None
    return int(value)


def as_date(value) -> date | None:
    if _blank(value):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


_TEXT_LIMITS = {
    "order_no": 80,
    "website_name": 120,
    "buyer_name": 160,
    "buyer_country": 80,
    "buyer_state": 80,
    "buyer_city": 80,
    "buyer_address": 300,
    "pin_code": 20,
    "currency": 3,
    "purchase_currency": 3,
    "order_item_id": 80,
    "item_code": 80,
    "isbn": 20,
}


def _assign(column_key: str, value):
    kind = COLUMN_BY_KEY[column_key].kind
    if kind == "money":
        return as_money(value)
    if kind == "int":
        return as_int(value)
    if kind == "date":
        return as_date(value)
    if _blank(value):
        return ""
    text = str(value).strip()
    if column_key in {"currency", "purchase_currency"}:
        text = text.upper()
    limit = _TEXT_LIMITS.get(column_key)
    return text[:limit] if limit else text


def _order_dict(order: ExtractedOrder) -> dict:
    payload = {key: getattr(order, key) for key in ORDER_KEYS}
    for key in _DATES:
        if payload[key] is not None:
            payload[key] = payload[key].isoformat()
    payload["confidence"] = dict(order.confidence or {})
    payload["sources"] = dict(order.sources or {})
    return payload


def _item_dict(item: OrderItem) -> dict:
    payload = {key: getattr(item, key) for key in ITEM_KEYS}
    payload["confidence"] = dict(item.confidence or {})
    payload["sources"] = dict(item.sources or {})
    return payload


def apply_validation(order: ExtractedOrder) -> dict:
    checked = validate_extraction(
        _order_dict(order),
        [_item_dict(item) for item in order.items],
        list(order.warnings or []),
    )
    order.uncertain_fields = checked["uncertain_fields"]
    if order.page is not None:
        order.page.extraction_status = checked["status"]
    return checked


def rollup_file(invoice: Invoice, *, finished: bool) -> None:
    pages = list(invoice.pages)
    invoice.total_items = sum(len(page.order.items) if page.order is not None else 0 for page in pages)
    invoice.is_duplicate = any(page.is_duplicate for page in pages)
    if not finished:
        invoice.processing_status = "processing"
        return
    if not pages:
        invoice.processing_status = "failed"
        invoice.extraction_status = "failed"
        return
    statuses = [page.extraction_status for page in pages]
    if all(status == "failed" for status in statuses):
        invoice.processing_status = "failed"
        invoice.extraction_status = "failed"
    else:
        invoice.processing_status = "done"
        if all(status == "success" for status in statuses):
            invoice.extraction_status = "success"
        elif all(status == "no_invoice" for status in statuses):
            invoice.extraction_status = "no_invoice"
        elif any(status == "failed" for status in statuses):
            invoice.extraction_status = "partial"
        elif any(status in {"completed_with_warnings", "needs_review", "no_invoice"} for status in statuses):
            invoice.extraction_status = "completed_with_warnings"
        else:
            invoice.extraction_status = "success"
    messages = [page.error_message for page in pages if page.error_message]
    if len(messages) == 1:
        invoice.error_message = messages[0]
    elif messages:
        invoice.error_message = f"{len(messages)} pages need attention."
    else:
        invoice.error_message = None


def revalidate(order: ExtractedOrder) -> dict:
    checked = apply_validation(order)
    rollup_file(order.invoice, finished=True)
    return checked


def _mark_manual(bucket_confidence: dict, bucket_sources: dict, key: str) -> tuple[dict, dict]:
    confidence = dict(bucket_confidence or {})
    sources = dict(bucket_sources or {})
    confidence[key] = 1.0
    sources[key] = "manual"
    return confidence, sources


def save_page_outcome(session: Session, page: InvoicePage, outcome: ExtractionOutcome) -> None:
    if page.order is not None:
        session.delete(page.order)
        session.flush()

    page.text_source = outcome.source or ""
    page.error_message = outcome.error_message
    page.is_duplicate = False
    page.duplicate_of_id = None
    page.processing_status = "failed" if outcome.status == "failed" else "done"
    page.extraction_status = outcome.status

    if outcome.status in {"failed", "no_invoice"} or not outcome.order:
        return

    order = ExtractedOrder(
        invoice_id=page.invoice_id,
        page=page,
        warnings=list(outcome.warnings),
        confidence={},
        sources={},
    )
    session.add(order)
    raw = outcome.order
    order.confidence = {key: float(value) for key, value in raw.get("confidence", {}).items()}
    order.sources = dict(raw.get("sources", {}))
    for key in ORDER_KEYS:
        setattr(order, key, _assign(key, raw.get(key)))
    order.purchase_price = as_money(raw.get("purchase_price"))
    currency = str(raw.get("purchase_currency") or "").strip().upper()
    order.purchase_currency = currency[:3]

    for raw_item in outcome.items:
        item = OrderItem(order=order, confidence={}, sources={})
        item.confidence = {key: float(value) for key, value in raw_item.get("confidence", {}).items()}
        item.sources = dict(raw_item.get("sources", {}))
        for key in ITEM_KEYS:
            setattr(item, key, _assign(key, raw_item.get(key)))
        item.qty = as_int(raw_item.get("qty"))
        session.add(item)
    session.flush()

    if order.order_no:
        other = session.scalar(
            select(ExtractedOrder).where(
                ExtractedOrder.order_no == order.order_no,
                ExtractedOrder.id != order.id,
            )
        )
        if other is not None:
            page.is_duplicate = True
            page.duplicate_of_id = other.page_id or other.invoice_id
            warnings = list(order.warnings or [])
            warnings.append(
                f"Order {order.order_no} was also found on another invoice. Both copies are included in the Excel file."
            )
            order.warnings = warnings

    apply_validation(order)


def apply_update(order: ExtractedOrder, item: OrderItem, changes: dict) -> None:
    for key, value in changes.items():
        if key in ORDER_KEYS:
            setattr(order, key, _assign(key, value))
            order.confidence, order.sources = _mark_manual(order.confidence, order.sources, key)
        elif key in ITEM_KEYS:
            setattr(item, key, _assign(key, value))
            item.confidence, item.sources = _mark_manual(item.confidence, item.sources, key)
    item.manually_edited = True
    revalidate(order)


def accept_uncertain(order: ExtractedOrder) -> None:
    """Operator confirms every current value, including ones the parser was unsure about."""
    uncertain = set(order.uncertain_fields or [])
    for key in list(uncertain):
        if key in ORDER_KEYS:
            order.confidence, order.sources = _mark_manual(order.confidence, order.sources, key)
        else:
            for item in order.items:
                item.confidence, item.sources = _mark_manual(item.confidence, item.sources, key)
    revalidate(order)


def missing_fields_for(order: ExtractedOrder, item: OrderItem) -> list[str]:
    missing = []
    for key in ORDER_KEYS:
        if _blank(getattr(order, key)):
            missing.append(key)
    for key in ITEM_KEYS:
        if _blank(getattr(item, key)):
            missing.append(key)
    return missing
