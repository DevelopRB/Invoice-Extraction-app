"""Text extraction: digital text first, OCR only when the page has almost no text."""

from __future__ import annotations

import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

_ALNUM = re.compile(r"[A-Za-z0-9]")


class PasswordProtectedError(Exception):
    pass


class UnreadablePdfError(Exception):
    pass


@dataclass
class PageText:
    page_number: int
    text: str
    source: str
    warnings: list[str] = field(default_factory=list)


@dataclass
class TextDocument:
    text: str
    source: str
    page_count: int
    pages: list[PageText] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _alnum_count(text: str) -> int:
    return len(_ALNUM.findall(text or ""))


def normalize_text(text: str) -> str:
    text = text.replace("\x00", "")
    text = text.replace("\u00a0", " ")
    text = text.replace("\u200b", "")
    # PDFs often extract a real hyphen as a soft hyphen or dash.
    for dash in ("\u00ad", "\u2010", "\u2011", "\u2012", "\u2013", "\u2014", "\u2212"):
        text = text.replace(dash, "-")
    text = text.replace("Â£", "£")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text


def resolve_tesseract_cmd(explicit_cmd: str = "") -> str:
    if explicit_cmd and Path(explicit_cmd).exists():
        return explicit_cmd
    windows_default = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
    if windows_default.exists():
        return str(windows_default)
    return shutil.which("tesseract") or ""


def tesseract_available(explicit_cmd: str = "") -> bool:
    return bool(resolve_tesseract_cmd(explicit_cmd))


def _pymupdf_pages(path: str) -> list[str]:
    document = pymupdf.open(path)
    try:
        if document.needs_pass:
            raise PasswordProtectedError("Password-protected PDF")
        return [(page.get_text("text") or "") for page in document]
    finally:
        document.close()


def _pdfplumber_pages(path: str) -> list[str]:
    import pdfplumber

    pages = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            pages.append(page.extract_text() or "")
    return pages


def _ocr_page(page, tesseract_cmd: str) -> str:
    import pytesseract
    from PIL import Image

    if tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
    pixmap = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
    image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
    return pytesseract.image_to_string(image) or ""


def render_page_pdf(path: str, page_number: int) -> bytes:
    """A one-page PDF so the preview shows only that invoice page."""
    document = pymupdf.open(path)
    try:
        if page_number < 1 or page_number > document.page_count:
            raise IndexError("Page is outside this PDF.")
        single = pymupdf.open()
        try:
            single.insert_pdf(document, from_page=page_number - 1, to_page=page_number - 1)
            return single.tobytes()
        finally:
            single.close()
    finally:
        document.close()


def extract_text(path: str, *, ocr_enabled: bool = True, tesseract_cmd: str = "") -> TextDocument:
    warnings: list[str] = []
    try:
        raw_pages = _pymupdf_pages(path)
    except PasswordProtectedError:
        raise
    except Exception as exc:
        raise UnreadablePdfError("Could not read this PDF. The file may be corrupt.") from exc

    sources = ["pymupdf"] * len(raw_pages)
    page_warnings: list[list[str]] = [[] for _ in raw_pages]
    weak = [index for index, text in enumerate(raw_pages) if _alnum_count(text) < 40]
    if weak:
        try:
            alternative = _pdfplumber_pages(path)
            for index in weak:
                if index < len(alternative) and _alnum_count(alternative[index]) > _alnum_count(raw_pages[index]):
                    raw_pages[index] = alternative[index]
                    sources[index] = "pdfplumber"
        except Exception:
            warnings.append("A second text extractor could not read this PDF.")
            for index in weak:
                page_warnings[index].append("A second text extractor could not read this page.")

    still_weak = [index for index, text in enumerate(raw_pages) if _alnum_count(text) < 40]
    if ocr_enabled and still_weak:
        resolved_ocr = resolve_tesseract_cmd(tesseract_cmd)
        if not resolved_ocr:
            note = "This page has little or no text, and Tesseract OCR is not installed."
            warnings.append("This PDF has little or no text, and Tesseract OCR is not installed.")
            for index in still_weak:
                page_warnings[index].append(note)
        else:
            document = pymupdf.open(path)
            try:
                if document.needs_pass:
                    raise PasswordProtectedError("Password-protected PDF")
                for index in still_weak:
                    try:
                        ocr = _ocr_page(document[index], resolved_ocr)
                        if _alnum_count(ocr) > _alnum_count(raw_pages[index]):
                            raw_pages[index] = ocr
                            sources[index] = "ocr"
                    except Exception:
                        page_warnings[index].append("OCR could not read this page.")
                        warnings.append("OCR could not read this PDF.")
            finally:
                document.close()

    pages = [
        PageText(
            page_number=index + 1,
            text=normalize_text(text),
            source=sources[index],
            warnings=page_warnings[index],
        )
        for index, text in enumerate(raw_pages)
    ]
    if any(page.source == "ocr" for page in pages):
        source = "ocr"
    elif any(page.source == "pdfplumber" for page in pages):
        source = "pdfplumber"
    else:
        source = "pymupdf"
    return TextDocument(
        text="\n".join(page.text for page in pages),
        source=source,
        page_count=len(pages),
        pages=pages,
        warnings=warnings,
    )
