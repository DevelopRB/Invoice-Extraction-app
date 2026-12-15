"""Field checks. A blank cell is a warning, never a failed extraction."""

from __future__ import annotations

import re

from app.extraction.isbn import normalize_isbn
from app.extraction.money import is_iso_currency
from app.fields import COLUMNS, COLUMN_BY_KEY


def _blank(value) -> bool:
    return value is None or value == ""


def _read(order: dict, item: dict, key: str, level: str):
    return item.get(key) if level == "item" else order.get(key)


def validate_extraction(
    order: dict,
    items: list[dict],
    warnings: list[str],
    *,
    uncertain_below: float = 0.75,
) -> dict:
    uncertain: set[str] = set()
    missing: set[str] = set()
    rows = items or [{}]

    def consider(bucket: dict, key: str) -> None:
        value = bucket.get(key)
        confidence = bucket.get("confidence", {}).get(key, 1.0)
        if _blank(value):
            return
        if confidence < uncertain_below:
            uncertain.add(key)
        column = COLUMN_BY_KEY.get(key)
        if column is None:
            return
        if column.kind == "int" and (not isinstance(value, int) or value < 0):
            uncertain.add(key)
        if column.kind == "money":
            try:
                if float(value) < 0:
                    uncertain.add(key)
            except (TypeError, ValueError):
                uncertain.add(key)
        if key == "currency" and not is_iso_currency(str(value)):
            uncertain.add(key)
        if key == "isbn":
            compact = re.sub(r"[^0-9Xx]", "", str(value)).upper()
            if not (re.fullmatch(r"\d{13}", compact) or normalize_isbn(str(value))):
                uncertain.add(key)

    for item in rows:
        for column in COLUMNS:
            value = _read(order, item, column.key, column.level)
            if _blank(value):
                missing.add(column.header)
            else:
                consider(item if column.level == "item" else order, column.key)

    status = "success" if not missing else "completed_with_warnings"
    return {
        "status": status,
        "missing_fields": sorted(missing),
        "uncertain_fields": sorted(uncertain),
        "warnings": warnings,
        "required_missing": [],
    }
