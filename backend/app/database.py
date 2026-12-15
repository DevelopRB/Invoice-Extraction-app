from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine, event, inspect, select
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


def _engine():
    url = get_settings().database_url
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    engine = create_engine(url, connect_args=connect_args)
    if url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _sqlite_pragmas(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


engine = _engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


_ORDER_COPY = """
    INSERT INTO extracted_orders (
        id, invoice_id, order_no, order_qty, website_name, purchase_date,
        buyer_name, buyer_country, buyer_state, buyer_city, buyer_address,
        pin_code, currency, shipping_price, ship_date, delivery_date,
        purchase_price, purchase_currency, confidence, sources, warnings, uncertain_fields
    )
    SELECT
        id, invoice_id, order_no, order_qty, website_name, purchase_date,
        buyer_name, buyer_country, buyer_state, buyer_city, buyer_address,
        pin_code, currency, shipping_price, ship_date, delivery_date,
        purchase_price, purchase_currency, confidence, sources, warnings, uncertain_fields
    FROM extracted_orders_legacy
"""


def upgrade_schema() -> None:
    """Add per-page invoice records without dropping an existing database."""
    from app.models import ExtractedOrder, Invoice, InvoicePage

    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    if "extracted_orders_legacy" in tables:
        _finish_orders_rebuild()
    elif "extracted_orders" in tables:
        columns = {column["name"] for column in inspector.get_columns("extracted_orders")}
        if "page_id" not in columns:
            _rebuild_orders_table()
    Base.metadata.create_all(bind=engine)
    _ensure_ops_columns()
    session = SessionLocal()
    try:
        invoices = list(session.scalars(select(Invoice)).all())
        for invoice in invoices:
            if invoice.pages:
                continue
            page = InvoicePage(
                invoice_id=invoice.id,
                page_number=1,
                processing_status=invoice.processing_status,
                extraction_status=invoice.extraction_status,
                error_message=invoice.error_message,
                text_source=invoice.text_source,
                is_duplicate=invoice.is_duplicate,
            )
            session.add(page)
            session.flush()
            for order in session.scalars(select(ExtractedOrder).where(ExtractedOrder.invoice_id == invoice.id)).all():
                if order.page_id is None:
                    order.page_id = page.id
        session.commit()
    finally:
        session.close()


def _ensure_ops_columns() -> None:
    """Add OPS fields to a database created before the 41-column export."""
    from sqlalchemy import text

    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    statements: list[str] = []
    if "extracted_orders" in tables:
        present = {column["name"] for column in inspector.get_columns("extracted_orders")}
        for name, size in (
            ("buyer_email", 160),
            ("buyer_phone", 40),
            ("buyer_address1", 160),
            ("buyer_address2", 160),
            ("buyer_address3", 160),
            ("recipient_name", 160),
            ("recipient_address1", 160),
            ("recipient_address2", 160),
            ("recipient_address3", 160),
            ("recipient_email", 160),
            ("recipient_pin_code", 20),
            ("recipient_phone", 40),
            ("recipient_country", 80),
            ("recipient_state", 80),
            ("recipient_city", 80),
            ("customer_remarks", 300),
            ("field1", 160),
            ("field2", 160),
            ("field3", 160),
            ("field4", 160),
            ("vat_type", 40),
            ("vat_no", 40),
        ):
            if name not in present:
                statements.append(
                    f"ALTER TABLE extracted_orders ADD COLUMN {name} VARCHAR({size}) DEFAULT ''"
                )
    if "order_items" in tables:
        present = {column["name"] for column in inspector.get_columns("order_items")}
        for name, size in (("author", 160), ("title", 240)):
            if name not in present:
                statements.append(f"ALTER TABLE order_items ADD COLUMN {name} VARCHAR({size}) DEFAULT ''")
    if not statements:
        return
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))


def _sqlite(script) -> None:
    raw = engine.raw_connection()
    try:
        cursor = raw.cursor()
        cursor.execute("PRAGMA foreign_keys=OFF")
        script(cursor)
        raw.commit()
    finally:
        raw.close()


def _drop_order_indexes(cursor) -> None:
    # Renaming a SQLite table keeps the old index names, which then collide.
    cursor.execute("DROP INDEX IF EXISTS ix_extracted_orders_order_no")
    cursor.execute("DROP INDEX IF EXISTS ix_extracted_orders_invoice_id")


def _retarget_order_items(cursor) -> None:
    definition = cursor.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='order_items'"
    ).fetchone()
    if definition is None or "extracted_orders_legacy" not in (definition[0] or ""):
        return
    from sqlalchemy.schema import CreateIndex, CreateTable

    from app.models import OrderItem

    cursor.execute("ALTER TABLE order_items RENAME TO order_items_legacy")
    cursor.execute("DROP INDEX IF EXISTS ix_order_items_order_id")
    cursor.execute(str(CreateTable(OrderItem.__table__).compile(dialect=engine.dialect)))
    for index in OrderItem.__table__.indexes:
        cursor.execute(str(CreateIndex(index).compile(dialect=engine.dialect)))
    cursor.execute("INSERT INTO order_items SELECT * FROM order_items_legacy")
    cursor.execute("DROP TABLE order_items_legacy")


def _finish_orders_rebuild() -> None:
    def script(cursor) -> None:
        count = cursor.execute("SELECT COUNT(*) FROM extracted_orders").fetchone()[0]
        if count == 0:
            cursor.execute(_ORDER_COPY)
        _drop_order_indexes(cursor)
        cursor.execute("CREATE INDEX IF NOT EXISTS ix_extracted_orders_order_no ON extracted_orders (order_no)")
        cursor.execute("CREATE INDEX IF NOT EXISTS ix_extracted_orders_invoice_id ON extracted_orders (invoice_id)")
        _retarget_order_items(cursor)
        cursor.execute("DROP TABLE IF EXISTS extracted_orders_legacy")

    _sqlite(script)


def _rebuild_orders_table() -> None:
    from app.models import ExtractedOrder

    def rename(cursor) -> None:
        cursor.execute("ALTER TABLE extracted_orders RENAME TO extracted_orders_legacy")
        _drop_order_indexes(cursor)

    _sqlite(rename)
    ExtractedOrder.__table__.create(bind=engine)

    def copy(cursor) -> None:
        cursor.execute(_ORDER_COPY)
        _retarget_order_items(cursor)
        cursor.execute("DROP TABLE extracted_orders_legacy")

    _sqlite(copy)


def get_db() -> Generator[Session, None, None]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
