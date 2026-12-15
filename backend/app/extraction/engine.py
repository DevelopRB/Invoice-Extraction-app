"""Run text extraction, field mapping, and validation as one pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.extraction.parser import find_order_numbers, page_invoice_kind, parse_invoice_text
from app.extraction.rules import RuleSet, load_rules
from app.extraction.text import PasswordProtectedError, TextDocument, UnreadablePdfError, extract_text
from app.extraction.validate import validate_extraction


@dataclass
class ExtractionOutcome:
    status: str
    error_message: str | None = None
    source: str = ""
    page_count: int = 0
    page_number: int = 1
    warnings: list[str] = field(default_factory=list)
    order: dict = field(default_factory=dict)
    items: list[dict] = field(default_factory=list)
    missing_fields: list[str] = field(default_factory=list)
    uncertain_fields: list[str] = field(default_factory=list)


def interpret_page(
    text: str,
    page_number: int,
    page_count: int,
    source: str,
    warnings: list[str],
    rules: RuleSet,
) -> ExtractionOutcome:
    """Extract one page. A page is one invoice unless it clearly holds several."""
    kind = page_invoice_kind(text, rules)
    if kind == "many":
        numbers = ", ".join(find_order_numbers(text, rules))
        return ExtractionOutcome(
            status="completed_with_warnings",
            error_message=(
                f"This page contains multiple invoices ({numbers}) and was not merged. "
                "Split the page so each invoice can be processed separately."
            ),
            source=source,
            page_count=page_count,
            page_number=page_number,
            warnings=[*warnings, f"Order numbers on this page: {numbers}."],
        )
    if kind == "none":
        return ExtractionOutcome(
            status="no_invoice",
            error_message="This page does not contain an invoice.",
            source=source,
            page_count=page_count,
            page_number=page_number,
            warnings=list(warnings),
        )

    order, items, parse_warnings = parse_invoice_text(text, rules)
    combined = [*warnings, *parse_warnings]
    checked = validate_extraction(order, items, combined, uncertain_below=rules.uncertain_below)
    return ExtractionOutcome(
        status=checked["status"],
        source=source,
        page_count=page_count,
        page_number=page_number,
        warnings=checked["warnings"],
        order=order,
        items=items,
        missing_fields=checked["missing_fields"],
        uncertain_fields=checked["uncertain_fields"],
    )


def extract_pages(
    path: str,
    rules: RuleSet | None = None,
    *,
    ocr_enabled: bool = True,
    tesseract_cmd: str = "",
) -> list[ExtractionOutcome]:
    """Read every page on its own. One bad page does not discard the others."""
    active_rules = rules or load_rules()
    try:
        document: TextDocument = extract_text(path, ocr_enabled=ocr_enabled, tesseract_cmd=tesseract_cmd)
    except PasswordProtectedError:
        return [
            ExtractionOutcome(
                status="failed",
                error_message="This PDF is password-protected and was not processed.",
                page_number=1,
            )
        ]
    except UnreadablePdfError:
        return [
            ExtractionOutcome(
                status="failed",
                error_message="This PDF could not be read. It may be corrupt.",
                page_number=1,
            )
        ]

    if not document.pages:
        message = "No readable text was found."
        if document.warnings:
            message = " ".join(document.warnings)
        return [
            ExtractionOutcome(
                status="failed",
                error_message=message,
                source=document.source,
                page_count=document.page_count,
                warnings=document.warnings,
            )
        ]

    outcomes: list[ExtractionOutcome] = []
    for page in document.pages:
        try:
            outcomes.append(
                interpret_page(
                    page.text,
                    page.page_number,
                    document.page_count,
                    page.source,
                    [*document.warnings, *page.warnings],
                    active_rules,
                )
            )
        except Exception:
            outcomes.append(
                ExtractionOutcome(
                    status="failed",
                    error_message="This page could not be processed.",
                    source=page.source,
                    page_count=document.page_count,
                    page_number=page.page_number,
                )
            )
    return outcomes


def extract_invoice(
    path: str,
    rules: RuleSet | None = None,
    *,
    ocr_enabled: bool = True,
    tesseract_cmd: str = "",
) -> ExtractionOutcome:
    """Single-invoice helper. Multi-page files are read with extract_pages."""
    outcomes = extract_pages(path, rules, ocr_enabled=ocr_enabled, tesseract_cmd=tesseract_cmd)
    if len(outcomes) == 1:
        return outcomes[0]
    invoices = [outcome for outcome in outcomes if outcome.status != "no_invoice"]
    if len(invoices) == 1:
        return invoices[0]
    return ExtractionOutcome(
        status="completed_with_warnings",
        error_message="This PDF contains more than one invoice. Each page is extracted separately.",
        page_count=outcomes[0].page_count if outcomes else 0,
        page_number=0,
        warnings=["Open the page list to review each invoice."],
    )
