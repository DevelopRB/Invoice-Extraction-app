"""Text of the acceptance-test receipt. Values match the operations brief."""

from __future__ import annotations

from pathlib import Path

import pymupdf

SAMPLE_LINES = [
    "vellichorbindings",
    "",
    "Order #4276859948",
    "Order date: 10 Dec 2026",
    "",
    "Ship to",
    "Thomas Poole",
    "2 Saint James Gardens",
    "Romford",
    "RM6 5RY",
    "United Kingdom",
    "",
    "The Night Watchman",
    "SKU: OBEW9780143027980",
    "Quantity: 1",
    "Price: £71.54",
    "",
    "Item total: £71.54",
    "Shop discount: -£7.15",
    "Subtotal: £64.39",
    "Delivery total: £3.66",
    "Order total: £68.05",
    "",
    "Scheduled to dispatch by 08 Jan 2027",
]


def build_pages(path: str | Path, pages: list[list[str]]) -> None:
    """Write one PDF page per invoice. Pages are not joined into a single invoice."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    document = pymupdf.open()
    font_path = Path(r"C:\Windows\Fonts\arial.ttf")
    try:
        for lines in pages:
            page = document.new_page(width=595, height=842)
            fontname = "helv"
            if font_path.exists():
                page.insert_font(fontname="arial", fontfile=str(font_path))
                fontname = "arial"
            y = 64
            for line in lines:
                if line:
                    page.insert_text((56, y), line, fontsize=11, fontname=fontname)
                y += 16
        document.save(destination)
    finally:
        document.close()


def build_text_pdf(path: str | Path, lines: list[str]) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    document = pymupdf.open()
    try:
        page = document.new_page(width=595, height=842)
        font_path = Path(r"C:\Windows\Fonts\arial.ttf")
        fontname = "helv"
        if font_path.exists():
            page.insert_font(fontname="arial", fontfile=str(font_path))
            fontname = "arial"
        y = 64
        for line in lines:
            if line:
                page.insert_text((56, y), line, fontsize=11, fontname=fontname)
            y += 18
            if y > 800:
                page = document.new_page(width=595, height=842)
                if fontname == "arial":
                    page.insert_font(fontname="arial", fontfile=str(font_path))
                y = 64
        document.save(destination)
    finally:
        document.close()


def write_sample(path: str | Path) -> None:
    build_text_pdf(path, SAMPLE_LINES)
