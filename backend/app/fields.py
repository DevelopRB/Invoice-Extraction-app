"""Single contract for the 21 Excel columns and their validation rules."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Column:
    key: str
    header: str
    kind: str  # text, int, money, date
    level: str  # order or item
    required: bool


COLUMNS: tuple[Column, ...] = (
    Column("order_no", "Order no.", "text", "order", True),
    Column("order_qty", "Order qty.", "int", "order", True),
    Column("website_name", "Website name", "text", "order", True),
    Column("purchase_date", "Purchase date", "date", "order", True),
    Column("buyer_name", "Buyer name", "text", "order", True),
    Column("buyer_country", "Buyer country", "text", "order", True),
    Column("buyer_state", "Buyer state", "text", "order", False),
    Column("buyer_city", "Buyer city", "text", "order", True),
    Column("buyer_address", "Buyer address", "text", "order", True),
    Column("pin_code", "Pin code", "text", "order", True),
    Column("currency", "Currency", "text", "order", True),
    Column("order_item_id", "Order item id", "text", "item", False),
    Column("item_code", "Item code", "text", "item", True),
    Column("isbn", "ISBN no", "text", "item", False),
    Column("qty", "Qty", "int", "item", True),
    Column("item_price", "Item price", "money", "item", True),
    Column("shipping_price", "Shipping price", "money", "order", False),
    Column("ship_date", "Ship date", "date", "order", False),
    Column("delivery_date", "Delivery date", "date", "order", False),
    Column("purchase_price", "Purchase price", "money", "order", True),
    Column("purchase_currency", "Purchase currency", "text", "order", True),
)

HEADERS: tuple[str, ...] = tuple(column.header for column in COLUMNS)
ORDER_KEYS: tuple[str, ...] = tuple(column.key for column in COLUMNS if column.level == "order")
ITEM_KEYS: tuple[str, ...] = tuple(column.key for column in COLUMNS if column.level == "item")
REQUIRED_KEYS: frozenset[str] = frozenset(column.key for column in COLUMNS if column.required)
COLUMN_BY_KEY: dict[str, Column] = {column.key: column for column in COLUMNS}
TEXT_KEYS: frozenset[str] = frozenset(
    column.key for column in COLUMNS if column.kind == "text"
)
# Identifiers that Excel must keep as text even when they look numeric.
FORCE_TEXT_KEYS: frozenset[str] = frozenset(
    {"order_no", "pin_code", "order_item_id", "item_code", "isbn", "currency", "purchase_currency", "website_name"}
)
