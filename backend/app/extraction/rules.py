"""Configurable label lists. Coordinates are never used."""

from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from pathlib import Path

_RULES_PATH = Path(__file__).with_name("rules.json")


@dataclass
class RuleSet:
    order_total_labels: list[str]
    shipping_labels: list[str]
    discount_labels: list[str]
    subtotal_labels: list[str]
    item_total_labels: list[str]
    ship_date_labels: list[str]
    purchase_date_labels: list[str]
    delivery_date_labels: list[str]
    website_labels: list[str]
    order_number_labels: list[str]
    sku_labels: list[str]
    address_labels: list[str]
    currency_labels: list[str]
    order_qty_labels: list[str]
    item_id_labels: list[str]
    price_labels: list[str]
    qty_labels: list[str]
    isbn_labels: list[str]
    header_stoplist: list[str] = field(default_factory=list)
    day_first: bool = True
    uncertain_below: float = 0.75

    def with_overrides(
        self,
        *,
        day_first: bool | None = None,
        extra_order_total_labels: list[str] | None = None,
        extra_ship_date_labels: list[str] | None = None,
        extra_purchase_date_labels: list[str] | None = None,
        extra_website_labels: list[str] | None = None,
    ) -> "RuleSet":
        return replace(
            self,
            day_first=self.day_first if day_first is None else day_first,
            order_total_labels=_extend(self.order_total_labels, extra_order_total_labels),
            ship_date_labels=_extend(self.ship_date_labels, extra_ship_date_labels),
            purchase_date_labels=_extend(self.purchase_date_labels, extra_purchase_date_labels),
            website_labels=_extend(self.website_labels, extra_website_labels),
        )


def _extend(base: list[str], extra: list[str] | None) -> list[str]:
    if not extra:
        return list(base)
    seen = {item.lower() for item in base}
    merged = list(base)
    for item in extra:
        cleaned = " ".join(item.split()).strip()
        if cleaned and cleaned.lower() not in seen:
            merged.append(cleaned)
            seen.add(cleaned.lower())
    return merged


def load_rules() -> RuleSet:
    data = json.loads(_RULES_PATH.read_text(encoding="utf-8"))
    return RuleSet(**data)
