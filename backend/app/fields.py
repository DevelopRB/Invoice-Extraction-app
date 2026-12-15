"""OPS upload columns. Purchase price stays internal and is not exported."""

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
    Column("order_no", "OrderID", "text", "order", False),
    Column("order_qty", "OrderQty", "int", "order", False),
    Column("website_name", "WebSiteName", "text", "order", False),
    Column("purchase_date", "PurchaseDate", "date", "order", False),
    Column("currency", "Currency", "text", "order", False),
    Column("buyer_name", "BuyerName", "text", "order", False),
    Column("buyer_email", "BuyerEmailID", "text", "order", False),
    Column("buyer_phone", "BuyerPhoneNo", "text", "order", False),
    Column("buyer_address1", "BuyerAddress1", "text", "order", False),
    Column("buyer_address2", "BuyerAddress2", "text", "order", False),
    Column("buyer_address3", "BuyerAddress3", "text", "order", False),
    Column("buyer_city", "BuyerCity", "text", "order", False),
    Column("buyer_state", "BuyerState", "text", "order", False),
    Column("pin_code", "BuyerPostalCode", "text", "order", False),
    Column("buyer_country", "BuyerCountry", "text", "order", False),
    Column("recipient_name", "RecipientName", "text", "order", False),
    Column("recipient_address1", "RecipientAddress1", "text", "order", False),
    Column("recipient_address2", "RecipientAddress2", "text", "order", False),
    Column("recipient_address3", "RecipientAddress3", "text", "order", False),
    Column("recipient_email", "RecipientEmailID", "text", "order", False),
    Column("recipient_pin_code", "RecipientPinCode", "text", "order", False),
    Column("recipient_phone", "RecipientPhoneNo", "text", "order", False),
    Column("recipient_country", "RecipientCountry", "text", "order", False),
    Column("recipient_state", "RecipientState", "text", "order", False),
    Column("recipient_city", "RecipientCity", "text", "order", False),
    Column("item_code", "ItemCode", "text", "item", False),
    Column("order_item_id", "OrderItemID", "text", "item", False),
    Column("isbn", "ISBNNo", "text", "item", False),
    Column("item_price", "ItemPrice", "money", "item", False),
    Column("author", "Author", "text", "item", False),
    Column("title", "Title", "text", "item", False),
    Column("shipping_price", "ShippingPrice", "money", "order", False),
    Column("customer_remarks", "CustomerRemarks", "text", "order", False),
    Column("field1", "Field1", "text", "order", False),
    Column("field2", "Field2", "text", "order", False),
    Column("field3", "Field3", "text", "order", False),
    Column("field4", "Field4", "text", "order", False),
    Column("vat_type", "VatType", "text", "order", False),
    Column("vat_no", "VatNo", "text", "order", False),
    Column("ship_date", "ShipDate", "date", "order", False),
    Column("delivery_date", "DeliveryDate", "date", "order", False),
)

HEADERS: tuple[str, ...] = tuple(column.header for column in COLUMNS)
ORDER_KEYS: tuple[str, ...] = tuple(column.key for column in COLUMNS if column.level == "order")
ITEM_KEYS: tuple[str, ...] = tuple(column.key for column in COLUMNS if column.level == "item")
REQUIRED_KEYS: frozenset[str] = frozenset()
COLUMN_BY_KEY: dict[str, Column] = {column.key: column for column in COLUMNS}
TEXT_KEYS: frozenset[str] = frozenset(column.key for column in COLUMNS if column.kind == "text")
FORCE_TEXT_KEYS: frozenset[str] = frozenset(
    {
        "order_no",
        "website_name",
        "currency",
        "buyer_email",
        "buyer_phone",
        "pin_code",
        "recipient_email",
        "recipient_pin_code",
        "recipient_phone",
        "item_code",
        "order_item_id",
        "isbn",
        "vat_no",
    }
)
INTERNAL_ORDER_KEYS: tuple[str, ...] = ("purchase_price", "purchase_currency")
