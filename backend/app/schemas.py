from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field


class InvoiceBrief(BaseModel):
    id: int
    filename: str
    size: int
    duplicate: bool = False
    message: str = ""
    processing_status: str
    extraction_status: str
    batch_id: int | None = None


class UploadResponse(BaseModel):
    batch_id: int | None
    invoices: list[InvoiceBrief]
    rejected: list[dict]


class ProcessRequest(BaseModel):
    invoice_ids: list[int] | None = None
    batch_id: int | None = None


class InvoiceOut(BaseModel):
    id: int
    batch_id: int | None
    filename: str
    file_size: int
    upload_date: datetime
    processed_at: datetime | None
    processing_status: str
    extraction_status: str
    total_items: int
    error_message: str | None
    text_source: str
    page_count: int
    is_duplicate: bool
    duplicate_of_id: int | None
    order_no: str = ""
    buyer_name: str = ""
    warnings: list[str] = Field(default_factory=list)


class ExtractionRow(BaseModel):
    id: int
    invoice_id: int
    order_id: int
    batch_id: int | None
    filename: str
    extraction_status: str
    processing_status: str
    is_duplicate: bool
    duplicate_of_id: int | None
    error_message: str | None
    warnings: list[str]
    uncertain_fields: list[str]
    missing_fields: list[str]
    sources: dict[str, str]
    manually_edited: bool
    order_no: str
    order_qty: int | None
    website_name: str
    purchase_date: date | None
    buyer_name: str
    buyer_country: str
    buyer_state: str
    buyer_city: str
    buyer_address: str
    pin_code: str
    currency: str
    order_item_id: str
    item_code: str
    isbn: str
    qty: int | None
    item_price: float | None
    shipping_price: float | None
    ship_date: date | None
    delivery_date: date | None
    purchase_price: float | None
    purchase_currency: str


class ExtractionUpdate(BaseModel):
    order_no: str | None = None
    order_qty: int | None = None
    website_name: str | None = None
    purchase_date: date | None = None
    buyer_name: str | None = None
    buyer_country: str | None = None
    buyer_state: str | None = None
    buyer_city: str | None = None
    buyer_address: str | None = None
    pin_code: str | None = None
    currency: str | None = None
    order_item_id: str | None = None
    item_code: str | None = None
    isbn: str | None = None
    qty: int | None = None
    item_price: float | None = None
    shipping_price: float | None = None
    ship_date: date | None = None
    delivery_date: date | None = None
    purchase_price: float | None = None
    purchase_currency: str | None = None


class Page(BaseModel):
    items: list
    total: int
    page: int
    page_size: int


class SettingsUpdate(BaseModel):
    day_first: bool | None = None
    ocr_enabled: bool | None = None
    extra_order_total_labels: list[str] | None = None
    extra_ship_date_labels: list[str] | None = None
    extra_purchase_date_labels: list[str] | None = None
    extra_website_labels: list[str] | None = None
