"""Field validation. Uncertain values stay visible and are never promoted to success."""

from __future__ import annotations

from app.extraction.isbn import normalize_isbn
from app.extraction.money import is_iso_currency
from app.fields import COLUMN_BY_KEY, REQUIRED_KEYS


def _blank(value) -> bool:
    return value is None or value == ""


def validate_extraction(
    order: dict,
    items: list[dict],
    warnings: list[str],
    *,
    uncertain_below: float = 0.75,
) -> dict:
    uncertain = set()
    missing = set()

    def consider(bucket: dict, key: str) -> None:
        value = bucket.get(key)
        confidence = bucket.get("confidence", {}).get(key, 1.0)
        if _blank(value):
            missing.add(key)
            return
        if confidence < uncertain_below:
            uncertain.add(key)
        column = COLUMN_BY_KEY[key]
        if column.kind == "int" and (not isinstance(value, int) or value < 0):
            uncertain.add(key)
        if column.kind == "money":
            try:
                if float(value) < 0:
                    uncertain.add(key)
            except (TypeError, ValueError):
                uncertain.add(key)
        if key in {"currency", "purchase_currency"} and not is_iso_currency(str(value)):
            uncertain.add(key)
        if key == "isbn" and normalize_isbn(str(value)) != str(value).replace("-", "").replace(" ", "").upper():
            uncertain.add(key)
        if key == "purchase_price":
            source = bucket.get("sources", {}).get("purchase_price", "")
            if source not in {"manual"} and "total" not in source.lower():
                uncertain.add(key)

    for key in order:
        if key in {"confidence", "sources"}:
            continue
        if key in COLUMN_BY_KEY:
            consider(order, key)
    for item in items:
        for key in item:
            if key in {"confidence", "sources"}:
                continue
            if key in COLUMN_BY_KEY:
                consider(item, key)

    required_missing = sorted(key for key in missing if key in REQUIRED_KEYS)
    any_value = any(not _blank(order.get(key)) for key in COLUMN_BY_KEY if key in order)
    any_item_value = any(
        not _blank(item.get(key)) for item in items for key in COLUMN_BY_KEY if key in item
    )
    if not any_value and not any_item_value:
        status = "needs_review"
    elif required_missing or uncertain:
        status = "needs_review"
    else:
        status = "success"

    return {
        "status": status,
        "missing_fields": sorted(missing),
        "uncertain_fields": sorted(uncertain),
        "warnings": warnings,
        "required_missing": required_missing,
    }
