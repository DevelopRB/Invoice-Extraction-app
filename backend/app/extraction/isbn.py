"""ISBN helpers. A SKU contributes an ISBN only when it ends in 13 digits."""

from __future__ import annotations

import re

_ISBN_13 = re.compile(r"97[89]\d{10}")
_ISBN_10 = re.compile(r"\d{9}[\dXx]")
_LABELED = re.compile(r"[^0-9Xx]+")


def isbn13_valid(value: str) -> bool:
    digits = re.sub(r"[^0-9]", "", value)
    if len(digits) != 13 or not digits.startswith(("978", "979")):
        return False
    total = sum(int(ch) * (1 if index % 2 == 0 else 3) for index, ch in enumerate(digits))
    return total % 10 == 0


def isbn10_valid(value: str) -> bool:
    raw = value.replace("-", "").replace(" ", "")
    if not re.fullmatch(r"\d{9}[\dXx]", raw):
        return False
    total = 0
    for index, ch in enumerate(raw):
        number = 10 if ch in "Xx" else int(ch)
        total += number * (10 - index)
    return total % 11 == 0


def normalize_isbn(value: str) -> str | None:
    """Return a checksum-valid ISBN, or None when the candidate is not an ISBN."""
    if not value:
        return None
    compact = _LABELED.sub("", value)
    for match in _ISBN_13.finditer(compact):
        candidate = match.group(0)
        if isbn13_valid(candidate):
            return candidate
    for match in _ISBN_10.finditer(compact):
        candidate = match.group(0).upper()
        if isbn10_valid(candidate):
            return candidate
    return None


def isbn_from_sku(sku: str) -> str | None:
    """Return the 13-digit suffix after a letter prefix. Leave anything else untouched."""
    if not sku:
        return None
    compact = re.sub(r"\s+", "", sku.strip())
    prefixed = re.fullmatch(r"[A-Za-z]+[-_]?(\d{13})", compact)
    if prefixed:
        return prefixed.group(1)
    if re.fullmatch(r"\d{13}", compact):
        return compact
    return None
