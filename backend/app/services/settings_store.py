"""Editable extraction labels. Patterns stay in code; operators can add phrases."""

from __future__ import annotations

import json

from sqlalchemy.orm import Session

from app.extraction.rules import RuleSet, load_rules
from app.models import AppSetting

_KEY = "extraction"
DEFAULTS = {
    "day_first": True,
    "ocr_enabled": True,
    "extra_order_total_labels": [],
    "extra_ship_date_labels": [],
    "extra_purchase_date_labels": [],
    "extra_website_labels": [],
}


def _clean_labels(values: list[str] | None) -> list[str]:
    if not values:
        return []
    cleaned: list[str] = []
    for value in values:
        text = " ".join(str(value).split()).strip()
        if text and len(text) <= 60 and text.lower() not in {item.lower() for item in cleaned}:
            cleaned.append(text)
        if len(cleaned) >= 30:
            break
    return cleaned


def get_settings_dict(session: Session) -> dict:
    row = session.get(AppSetting, _KEY)
    if row is None:
        return dict(DEFAULTS)
    try:
        stored = json.loads(row.value)
    except json.JSONDecodeError:
        stored = {}
    merged = dict(DEFAULTS)
    merged.update({key: stored[key] for key in DEFAULTS if key in stored})
    for key in DEFAULTS:
        if key.startswith("extra_"):
            merged[key] = _clean_labels(merged[key])
    return merged


def save_settings(session: Session, updates: dict) -> dict:
    current = get_settings_dict(session)
    for key, value in updates.items():
        if value is None or key not in DEFAULTS:
            continue
        if key.startswith("extra_"):
            current[key] = _clean_labels(value)
        else:
            current[key] = bool(value)
    row = session.get(AppSetting, _KEY)
    payload = json.dumps(current)
    if row is None:
        session.add(AppSetting(key=_KEY, value=payload))
    else:
        row.value = payload
    session.commit()
    return current


def runtime_rules(session: Session) -> tuple[RuleSet, bool]:
    current = get_settings_dict(session)
    rules = load_rules().with_overrides(
        day_first=bool(current["day_first"]),
        extra_order_total_labels=current["extra_order_total_labels"],
        extra_ship_date_labels=current["extra_ship_date_labels"],
        extra_purchase_date_labels=current["extra_purchase_date_labels"],
        extra_website_labels=current["extra_website_labels"],
    )
    return rules, bool(current["ocr_enabled"])
