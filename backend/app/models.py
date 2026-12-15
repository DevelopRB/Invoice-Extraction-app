"""Relational model.

Suggested invoice / order / item tables are kept, with buyer and shipping
details stored as columns so each Excel field can be edited on its own.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Batch(Base):
    __tablename__ = "batches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    invoices: Mapped[list["Invoice"]] = relationship(back_populates="batch")


class Invoice(Base):
    __tablename__ = "invoices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    batch_id: Mapped[int | None] = mapped_column(ForeignKey("batches.id"))
    original_filename: Mapped[str] = mapped_column(String(200))
    stored_name: Mapped[str] = mapped_column(String(80), unique=True)
    file_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    file_size: Mapped[int] = mapped_column(Integer)
    upload_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    processing_status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    extraction_status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    total_items: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    text_source: Mapped[str] = mapped_column(String(20), default="")
    page_count: Mapped[int] = mapped_column(Integer, default=0)
    is_duplicate: Mapped[bool] = mapped_column(Boolean, default=False)
    duplicate_of_id: Mapped[int | None] = mapped_column(Integer, nullable=True)

    batch: Mapped[Batch | None] = relationship(back_populates="invoices")
    pages: Mapped[list["InvoicePage"]] = relationship(
        back_populates="invoice",
        cascade="all, delete-orphan",
        order_by="InvoicePage.page_number",
    )


class InvoicePage(Base):
    """One extracted invoice. A PDF page is its own record."""

    __tablename__ = "invoice_pages"
    __table_args__ = (UniqueConstraint("invoice_id", "page_number", name="uq_invoice_page"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id", ondelete="CASCADE"), index=True)
    page_number: Mapped[int] = mapped_column(Integer)
    processing_status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    extraction_status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    text_source: Mapped[str] = mapped_column(String(20), default="")
    is_duplicate: Mapped[bool] = mapped_column(Boolean, default=False)
    duplicate_of_id: Mapped[int | None] = mapped_column(Integer, nullable=True)

    invoice: Mapped[Invoice] = relationship(back_populates="pages")
    order: Mapped["ExtractedOrder | None"] = relationship(
        back_populates="page", cascade="all, delete-orphan", uselist=False
    )


class ExtractedOrder(Base):
    __tablename__ = "extracted_orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id", ondelete="CASCADE"), index=True)
    page_id: Mapped[int | None] = mapped_column(ForeignKey("invoice_pages.id", ondelete="CASCADE"), unique=True)
    order_no: Mapped[str] = mapped_column(String(80), default="", index=True)
    order_qty: Mapped[int | None] = mapped_column(Integer, nullable=True)
    website_name: Mapped[str] = mapped_column(String(120), default="")
    purchase_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    buyer_name: Mapped[str] = mapped_column(String(160), default="")
    buyer_email: Mapped[str] = mapped_column(String(160), default="")
    buyer_phone: Mapped[str] = mapped_column(String(40), default="")
    buyer_country: Mapped[str] = mapped_column(String(80), default="")
    buyer_state: Mapped[str] = mapped_column(String(80), default="")
    buyer_city: Mapped[str] = mapped_column(String(80), default="")
    buyer_address: Mapped[str] = mapped_column(String(300), default="")
    buyer_address1: Mapped[str] = mapped_column(String(160), default="")
    buyer_address2: Mapped[str] = mapped_column(String(160), default="")
    buyer_address3: Mapped[str] = mapped_column(String(160), default="")
    pin_code: Mapped[str] = mapped_column(String(20), default="")
    recipient_name: Mapped[str] = mapped_column(String(160), default="")
    recipient_address1: Mapped[str] = mapped_column(String(160), default="")
    recipient_address2: Mapped[str] = mapped_column(String(160), default="")
    recipient_address3: Mapped[str] = mapped_column(String(160), default="")
    recipient_email: Mapped[str] = mapped_column(String(160), default="")
    recipient_pin_code: Mapped[str] = mapped_column(String(20), default="")
    recipient_phone: Mapped[str] = mapped_column(String(40), default="")
    recipient_country: Mapped[str] = mapped_column(String(80), default="")
    recipient_state: Mapped[str] = mapped_column(String(80), default="")
    recipient_city: Mapped[str] = mapped_column(String(80), default="")
    customer_remarks: Mapped[str] = mapped_column(String(300), default="")
    field1: Mapped[str] = mapped_column(String(160), default="")
    field2: Mapped[str] = mapped_column(String(160), default="")
    field3: Mapped[str] = mapped_column(String(160), default="")
    field4: Mapped[str] = mapped_column(String(160), default="")
    vat_type: Mapped[str] = mapped_column(String(40), default="")
    vat_no: Mapped[str] = mapped_column(String(40), default="")
    currency: Mapped[str] = mapped_column(String(3), default="")
    shipping_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    ship_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    delivery_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    purchase_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    purchase_currency: Mapped[str] = mapped_column(String(3), default="")
    confidence: Mapped[dict] = mapped_column(JSON, default=dict)
    sources: Mapped[dict] = mapped_column(JSON, default=dict)
    warnings: Mapped[list] = mapped_column(JSON, default=list)
    uncertain_fields: Mapped[list] = mapped_column(JSON, default=list)

    invoice: Mapped[Invoice] = relationship()
    page: Mapped[InvoicePage | None] = relationship(back_populates="order")
    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan", order_by="OrderItem.id"
    )


class OrderItem(Base):
    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("extracted_orders.id", ondelete="CASCADE"), index=True)
    order_item_id: Mapped[str] = mapped_column(String(80), default="")
    item_code: Mapped[str] = mapped_column(String(80), default="")
    isbn: Mapped[str] = mapped_column(String(20), default="")
    author: Mapped[str] = mapped_column(String(160), default="")
    title: Mapped[str] = mapped_column(String(240), default="")
    qty: Mapped[int | None] = mapped_column(Integer, nullable=True)
    item_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence: Mapped[dict] = mapped_column(JSON, default=dict)
    sources: Mapped[dict] = mapped_column(JSON, default=dict)
    manually_edited: Mapped[bool] = mapped_column(Boolean, default=False)

    order: Mapped[ExtractedOrder] = relationship(back_populates="items")


class ExportFile(Base):
    __tablename__ = "export_files"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    filename: Mapped[str] = mapped_column(String(180))
    stored_name: Mapped[str] = mapped_column(String(80), unique=True)
    row_count: Mapped[int] = mapped_column(Integer, default=0)
    batch_id: Mapped[int | None] = mapped_column(Integer, nullable=True)


class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="{}")
