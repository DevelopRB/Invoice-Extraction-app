"""Detect the currency actually printed on an invoice.

Symbols are mapped to ISO codes only when the mark is unambiguous, or when the
invoice itself identifies an ambiguous mark. A bare "$" or "¥" is never guessed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

# Marks that identify one ISO code on their own.
UNAMBIGUOUS_SYMBOLS = {
    "£": "GBP",
    "€": "EUR",
    "₹": "INR",
    "US$": "USD",
    "A$": "AUD",
    "AU$": "AUD",
    "C$": "CAD",
    "CA$": "CAD",
    "CDN$": "CAD",
    "NZ$": "NZD",
    "HK$": "HKD",
    "S$": "SGD",
}

# The same glyph is used by more than one currency.
AMBIGUOUS_SYMBOLS = {
    "$": ("USD", "CAD", "AUD", "NZD", "SGD", "HKD", "MXN"),
    "¥": ("JPY", "CNY"),
    "RS": ("INR", "PKR", "LKR", "NPR"),
}

# A country line is supporting evidence for an ambiguous symbol, not a currency by itself.
_COUNTRY_CURRENCY = {
    "united kingdom": "GBP",
    "great britain": "GBP",
    "united states": "USD",
    "united states of america": "USD",
    "usa": "USD",
    "u.s.a.": "USD",
    "us": "USD",
    "canada": "CAD",
    "australia": "AUD",
    "new zealand": "NZD",
    "singapore": "SGD",
    "hong kong": "HKD",
    "mexico": "MXN",
    "japan": "JPY",
    "china": "CNY",
    "india": "INR",
    "switzerland": "CHF",
    "egypt": "EGP",
    "lebanon": "LBP",
    "syria": "SYP",
    "pakistan": "PKR",
    "sri lanka": "LKR",
    "nepal": "NPR",
}

_POUND_CONFLICTS = {"EGP", "LBP", "SYP"}

_NAMES = (
    ("pound sterling", "GBP"),
    ("british pound", "GBP"),
    ("sterling", "GBP"),
    ("united states dollar", "USD"),
    ("u.s. dollar", "USD"),
    ("us dollar", "USD"),
    ("american dollar", "USD"),
    ("canadian dollar", "CAD"),
    ("australian dollar", "AUD"),
    ("new zealand dollar", "NZD"),
    ("hong kong dollar", "HKD"),
    ("singapore dollar", "SGD"),
    ("indian rupee", "INR"),
    ("japanese yen", "JPY"),
    ("chinese yuan", "CNY"),
    ("renminbi", "CNY"),
    ("swiss franc", "CHF"),
    ("euro", "EUR"),
    ("yen", "JPY"),
    ("yuan", "CNY"),
)

_TLD_CURRENCY = (
    (re.compile(r"https?://\S+\.com\.au\b", re.IGNORECASE), "AUD"),
    (re.compile(r"https?://\S+\.co\.nz\b", re.IGNORECASE), "NZD"),
    (re.compile(r"https?://\S+\.ca\b", re.IGNORECASE), "CAD"),
    (re.compile(r"https?://\S+\.co\.jp\b", re.IGNORECASE), "JPY"),
    (re.compile(r"https?://\S+\.com\.hk\b", re.IGNORECASE), "HKD"),
)

ISO_CURRENCIES = {
    "AED", "AFN", "ALL", "AMD", "ANG", "AOA", "ARS", "AUD", "AWG", "AZN",
    "BAM", "BBD", "BDT", "BGN", "BHD", "BIF", "BMD", "BND", "BOB", "BRL",
    "BSD", "BTN", "BWP", "BYN", "BZD", "CAD", "CDF", "CHF", "CLP", "CNY",
    "COP", "CRC", "CUP", "CVE", "CZK", "DJF", "DKK", "DOP", "DZD", "EGP",
    "ERN", "ETB", "EUR", "FJD", "FKP", "GBP", "GEL", "GHS", "GIP", "GMD",
    "GNF", "GTQ", "GYD", "HKD", "HNL", "HRK", "HTG", "HUF", "IDR", "ILS",
    "INR", "IQD", "IRR", "ISK", "JMD", "JOD", "JPY", "KES", "KGS", "KHR",
    "KMF", "KPW", "KRW", "KWD", "KYD", "KZT", "LAK", "LBP", "LKR", "LRD",
    "LSL", "LYD", "MAD", "MDL", "MGA", "MKD", "MMK", "MNT", "MOP", "MRU",
    "MUR", "MVR", "MWK", "MXN", "MYR", "MZN", "NAD", "NGN", "NIO", "NOK",
    "NPR", "NZD", "OMR", "PAB", "PEN", "PGK", "PHP", "PKR", "PLN", "PYG",
    "QAR", "RON", "RSD", "RUB", "RWF", "SAR", "SBD", "SCR", "SDG", "SEK",
    "SGD", "SHP", "SLE", "SLL", "SOS", "SRD", "STN", "SVC", "SYP", "SZL",
    "THB", "TJS", "TMT", "TND", "TOP", "TRY", "TTD", "TWD", "TZS", "UAH",
    "UGX", "USD", "UYU", "UZS", "VES", "VND", "VUV", "WST", "XAF", "XCD",
    "XOF", "XPF", "YER", "ZAR", "ZMW", "ZWL",
}

_MARK = r"CDN\$|US\$|NZ\$|AU\$|HK\$|CA\$|A\$|C\$|S\$|Rs\.?|£|€|₹|¥|￥|\$|[A-Z]{3}"
_MONEY_RE = re.compile(
    rf"""
    (?P<neg>[-−(])?\s*
    (?:(?<![A-Za-z])(?P<cur>{_MARK}))?\s*
    (?P<amt>\d{{1,3}}(?:,\d{{2}})*,\d{{3}}|\d{{1,3}}(?:,\d{{3}})+|\d+)
    (?:\.(?P<dec>\d{{2}}))?
    \s*
    (?:(?<![A-Za-z])(?P<cur2>{_MARK}))?
    \s*(?P<end>\))?
    """,
    re.IGNORECASE | re.VERBOSE,
)
_LABEL_MARK = re.compile(
    rf"(?:purchase\s+currency|currency(?:\s+code)?)\s*[:\-]?\s*({_MARK})(?!\w)",
    re.IGNORECASE,
)
_LABEL_ONLY = re.compile(r"(?:purchase\s+currency|currency(?:\s+code)?)\s*[:\-]?\s*$", re.IGNORECASE)
_IN_CODE = re.compile(
    r"\b(?:paid|prices|priced|charged|billed|denominated)\s+in\s+([A-Za-z]{3})\b",
    re.IGNORECASE,
)
_SYMBOL_ALIASES = {
    "US$": "US$",
    "A$": "A$",
    "AU$": "AU$",
    "C$": "C$",
    "CA$": "CA$",
    "CDN$": "CDN$",
    "NZ$": "NZ$",
    "HK$": "HK$",
    "S$": "S$",
    "RS": "RS",
}


@dataclass(frozen=True)
class Money:
    amount: Decimal
    currency: str | None
    raw: str
    symbol: str | None = None


@dataclass(frozen=True)
class CurrencyDetection:
    code: str | None
    confidence: float
    ambiguous: bool
    source: str
    candidates: tuple[str, ...] = ()


def is_iso_currency(code: str | None) -> bool:
    return bool(code) and code.upper() in ISO_CURRENCIES


def _normalize_mark(token: str | None) -> str | None:
    if not token:
        return None
    raw = token.strip()
    if raw in {"£", "€", "₹", "$"}:
        return raw
    if raw in {"¥", "￥"}:
        return "¥"
    compact = re.sub(r"[\s.]+", "", raw).upper()
    if compact in _SYMBOL_ALIASES:
        return _SYMBOL_ALIASES[compact]
    if compact in ISO_CURRENCIES:
        return compact
    return None


def _iter_money(text: str):
    for match in _MONEY_RE.finditer(text or ""):
        mark = _normalize_mark(match.group("cur")) or _normalize_mark(match.group("cur2"))
        if mark is None and match.group("dec") is None:
            continue
        yield match, mark


def _document_marks(text: str) -> list[str]:
    marks: list[str] = []

    def add(mark: str | None) -> None:
        if mark and mark not in marks:
            marks.append(mark)

    for _match, mark in _iter_money(text):
        add(mark)
    for match in _LABEL_MARK.finditer(text or ""):
        add(_normalize_mark(match.group(1)))
    lines = (text or "").splitlines()
    for index, line in enumerate(lines):
        if not _LABEL_ONLY.match(line.strip()) or index + 1 >= len(lines):
            continue
        nxt = lines[index + 1].strip()
        if nxt:
            add(_normalize_mark(nxt.split()[0].strip(".,")))
    for match in _IN_CODE.finditer(text or ""):
        add(_normalize_mark(match.group(1)))
    return marks


def _explicit_names(text: str) -> set[str]:
    lowered = (text or "").lower()
    found: set[str] = set()
    for phrase, code in _NAMES:
        pattern = r"\b" + r"\s+".join(re.escape(part) for part in phrase.split()) + r"s?\b"
        if re.search(pattern, lowered):
            found.add(code)
    return found


def _context_codes(text: str) -> set[str]:
    found: set[str] = set()
    for raw in (text or "").splitlines():
        line = raw.strip().lower().strip(" .")
        line = re.sub(r"^(?:country|nation)\s*[:\-]\s*", "", line)
        code = _COUNTRY_CURRENCY.get(line)
        if code:
            found.add(code)
    for pattern, code in _TLD_CURRENCY:
        if pattern.search(text or ""):
            found.add(code)
    return found


def _ambiguous(message: str, candidates: tuple[str, ...] | set[str]) -> CurrencyDetection:
    ordered = tuple(candidates) if isinstance(candidates, tuple) else tuple(sorted(candidates))
    return CurrencyDetection(None, 0.2, True, message, ordered)


def _ambiguous_symbol(symbol: str, options: tuple[str, ...]) -> CurrencyDetection:
    listed = ", ".join(options)
    return _ambiguous(
        f"Currency symbol {symbol} is ambiguous ({listed}) and the invoice does not identify which one.",
        options,
    )


def _conflict(left: str, right: str) -> CurrencyDetection:
    pair = tuple(sorted({left, right}))
    return _ambiguous(
        f"The invoice states {left} and {right}. Confirm the currency before export.",
        pair,
    )


def _resolved(code: str, confidence: float, source: str) -> CurrencyDetection:
    return CurrencyDetection(code, confidence, False, source, (code,))


def _codes_and_symbols(text: str) -> tuple[set[str], list[str]]:
    codes: set[str] = set()
    symbols: list[str] = []
    for mark in _document_marks(text):
        if mark in ISO_CURRENCIES:
            codes.add(mark)
        elif mark not in symbols:
            symbols.append(mark)
    return codes, symbols


def _conflicts(code: str, symbols: list[str]) -> bool:
    for symbol in symbols:
        if symbol in UNAMBIGUOUS_SYMBOLS and UNAMBIGUOUS_SYMBOLS[symbol] != code:
            return True
        if symbol in AMBIGUOUS_SYMBOLS and code not in AMBIGUOUS_SYMBOLS[symbol]:
            return True
    return False


def _resolve_ambiguous(
    symbol: str,
    options: tuple[str, ...],
    codes: set[str],
    names: set[str],
    text: str,
) -> CurrencyDetection:
    option_set = set(options)
    if len(codes) == 1:
        code = next(iter(codes))
        if code in option_set:
            return _resolved(code, 0.99, "explicit currency code")
        return _conflict(symbol, code)
    if len(codes) > 1:
        return _ambiguous(
            f"The invoice names more than one currency ({', '.join(sorted(codes))}).",
            codes,
        )
    if len(names) == 1:
        code = next(iter(names))
        if code in option_set:
            return _resolved(code, 0.97, "explicit currency name")
        return _conflict(symbol, code)
    if len(names) > 1:
        return _ambiguous(
            f"The invoice names more than one currency ({', '.join(sorted(names))}).",
            names,
        )
    countries = [code for code in _context_codes(text) if code in option_set]
    if len(countries) == 1:
        return _resolved(countries[0], 0.92, f"currency symbol {symbol} identified from the invoice")
    if len(countries) > 1:
        return _ambiguous(
            f"Currency symbol {symbol} matches more than one country ({', '.join(sorted(countries))}).",
            tuple(countries),
        )
    return _ambiguous_symbol(symbol, options)


def _resolve_symbol(symbol: str, text: str) -> CurrencyDetection:
    """Resolve one mark using the rest of the invoice as context."""
    mark = _normalize_mark(symbol) or symbol
    codes, symbols = _codes_and_symbols(text)
    names = _explicit_names(text)
    if mark in ISO_CURRENCIES:
        codes = set(codes)
        codes.add(mark)
    if mark in AMBIGUOUS_SYMBOLS:
        return _resolve_ambiguous(mark, AMBIGUOUS_SYMBOLS[mark], codes, names, text)

    symbol_code = UNAMBIGUOUS_SYMBOLS.get(mark)
    if symbol_code is None and mark in ISO_CURRENCIES:
        symbol_code = mark
    if symbol_code is None:
        return CurrencyDetection(None, 0.0, False, "no currency found", ())

    if len(codes) > 1 or (codes and codes != {symbol_code}):
        others = codes - {symbol_code}
        if others:
            return _conflict(symbol_code, next(iter(others)))
    if len(codes) == 1:
        return _resolved(next(iter(codes)), 0.99, "explicit currency code")
    if len(names) == 1:
        named = next(iter(names))
        if named != symbol_code:
            return _conflict(symbol_code, named)
        return _resolved(named, 0.97, "explicit currency name")
    if len(names) > 1:
        return _ambiguous(
            f"The invoice names more than one currency ({', '.join(sorted(names))}).",
            names,
        )
    if _conflicts(symbol_code, [item for item in symbols if item != mark]):
        return _ambiguous("The invoice uses more than one currency.", ())
    if symbol_code == "GBP" and _context_codes(text) & _POUND_CONFLICTS:
        return _ambiguous(
            "The £ symbol does not match the country on the invoice.",
            ("GBP", *_POUND_CONFLICTS & _context_codes(text)),
        )
    source = "explicit currency code" if mark in ISO_CURRENCIES else f"currency symbol {mark}"
    confidence = 0.99 if mark in ISO_CURRENCIES else 0.96
    return _resolved(symbol_code, confidence, source)


def detect_currency(pdf_text: str) -> CurrencyDetection:
    """Identify the invoice currency.

    Priority is an explicit ISO code, then a currency name, then a symbol read
    with the invoice context. Country and website evidence only break a tie for
    an ambiguous symbol. Unresolved "$" or "¥" is returned as ambiguous so the
    invoice can be reviewed instead of assigned a guessed code.
    """
    text = pdf_text or ""
    codes, symbols = _codes_and_symbols(text)
    names = _explicit_names(text)

    if len(codes) == 1:
        code = next(iter(codes))
        if names and names != {code}:
            return _conflict(code, next(iter(names - {code})))
        if _conflicts(code, symbols):
            return _conflict(code, symbols[0])
        return _resolved(code, 0.99, "explicit currency code")
    if len(codes) > 1:
        return _ambiguous(
            f"The invoice names more than one currency ({', '.join(sorted(codes))}).",
            codes,
        )

    if len(names) == 1:
        code = next(iter(names))
        if _conflicts(code, symbols):
            return _conflict(code, symbols[0])
        return _resolved(code, 0.97, "explicit currency name")
    if len(names) > 1:
        return _ambiguous(
            f"The invoice names more than one currency ({', '.join(sorted(names))}).",
            names,
        )

    if not symbols:
        return CurrencyDetection(None, 0.0, False, "no currency found", ())

    resolved = [_resolve_symbol(symbol, text) for symbol in symbols]
    clear = [item for item in resolved if item.code and not item.ambiguous]
    unclear = [item for item in resolved if item.ambiguous]
    found = {item.code for item in clear}
    if len(found) == 1 and not unclear:
        return clear[0]
    if unclear and not found:
        return unclear[0]
    candidates: set[str] = set()
    for item in resolved:
        candidates.update(item.candidates)
    return _ambiguous("The invoice uses more than one currency.", candidates)


def currency_for_amount(amount: Money, pdf_text: str) -> CurrencyDetection:
    """Currency of one amount, normally the order total, using the whole invoice."""
    if amount.symbol:
        return _resolve_symbol(amount.symbol, pdf_text)
    if amount.currency and is_iso_currency(amount.currency):
        return _resolve_symbol(amount.currency, pdf_text)
    return detect_currency(pdf_text)


def parse_money(text: str) -> Money | None:
    """Return the last amount on the line that has a currency mark or cents.

    Ambiguous symbols are kept on ``symbol`` and do not receive an ISO code here.
    """
    if not text:
        return None
    found: Money | None = None
    for match, mark in _iter_money(text):
        amount_txt = match.group("amt").replace(",", "")
        decimal = match.group("dec")
        if decimal is not None:
            amount_txt = f"{amount_txt}.{decimal}"
        try:
            amount = Decimal(amount_txt)
        except InvalidOperation:
            continue
        if match.group("neg") or match.group("end"):
            amount = -amount
        currency = None
        if mark in UNAMBIGUOUS_SYMBOLS:
            currency = UNAMBIGUOUS_SYMBOLS[mark]
        elif mark in ISO_CURRENCIES:
            currency = mark
        found = Money(amount=amount, currency=currency, raw=match.group(0).strip(), symbol=mark)
    return found


def quantize_money(amount: Decimal | None) -> Decimal | None:
    if amount is None:
        return None
    return amount.quantize(Decimal("0.01"))
