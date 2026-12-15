"""Label-driven invoice parser.

Layouts differ, so fields are found by configurable phrases and nearby values.
Page coordinates are intentionally unused.
"""

from __future__ import annotations

import re
from decimal import Decimal

from app.extraction.address import canonical_country, parse_address_block
from app.extraction.dates import parse_date
from app.extraction.isbn import isbn_from_sku, normalize_isbn
from app.extraction.money import Money, currency_for_amount, detect_currency, parse_money, quantize_money
from app.extraction.rules import RuleSet
from app.fields import ITEM_KEYS, ORDER_KEYS

_SECTION_HINTS = (
    "sku",
    "item code",
    "item total",
    "order total",
    "grand total",
    "subtotal",
    "sub-total",
    "quantity",
    "qty",
    "price",
    "scheduled",
    "shop discount",
    "discount",
    "order #",
    "order date",
    "purchase date",
    "invoice date",
    "delivery total",
    "postage",
)


def _label_rest(line: str, label: str) -> str | None:
    text = re.sub(r"\s+", " ", line).strip()
    body = re.escape(label.strip()).replace(r"\ ", r"\s+")
    boundary = r"(?!\w)" if label.strip()[-1:].isalnum() else ""
    pattern = re.compile(rf"^{body}{boundary}\s*[:.#\-]*\s*(.*)$", re.IGNORECASE)
    match = pattern.match(text)
    if not match:
        return None
    return match.group(1).strip()


def _match_labels(line: str, labels: list[str]) -> tuple[str, str] | None:
    for label in sorted(labels, key=len, reverse=True):
        rest = _label_rest(line, label)
        if rest is not None:
            return label, rest
    return None


def _lines(text: str) -> list[str]:
    return [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]


def _identifier(rest: str) -> str | None:
    if not rest:
        return None
    token = rest.split()[0].strip(".,;:()[]")
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9\-/]{3,}", token) and re.search(r"\d", token):
        return token
    return None


def _clean_website(rest: str) -> str | None:
    if not rest:
        return None
    part = rest.split("|")[0].strip()
    part = re.sub(r"^(?:the\s+)?(?:shop\s+)?", "", part, flags=re.IGNORECASE).strip()
    part = part.strip(" .")
    if not part or len(part) > 80:
        return None
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._\-&']{0,79}", part):
        return None
    lowered = part.lower()
    if any(word in lowered for word in ("discount", "total", "subtotal", "quantity", "invoice", "receipt")):
        return None
    if lowered in {"order", "date", "price", "shipping", "delivery", "qty", "shop", "store", "seller"}:
        return None
    return part


def _empty_order() -> dict:
    order = {key: "" for key in ORDER_KEYS}
    for key in ("order_qty", "shipping_price", "purchase_price", "purchase_date", "ship_date", "delivery_date"):
        order[key] = None
    order["purchase_currency"] = ""
    order["confidence"] = {}
    order["sources"] = {}
    return order


def _empty_item() -> dict:
    item = {key: "" for key in ITEM_KEYS}
    item["qty"] = None
    item["item_price"] = None
    item["confidence"] = {}
    item["sources"] = {}
    return item


def _put(bucket: dict, key: str, value, confidence: float, source: str) -> None:
    bucket[key] = value
    if value not in (None, ""):
        bucket["confidence"][key] = confidence
        bucket["sources"][key] = source


def _money_near(lines: list[str], index: int, rest: str) -> Money | None:
    found = parse_money(rest)
    if found:
        return found
    if index + 1 < len(lines):
        return parse_money(lines[index + 1])
    return None


def _summary(lines: list[str], rules: RuleSet) -> tuple[dict[str, Money], set[int]]:
    groups = (
        ("order_total", rules.order_total_labels),
        ("shipping", rules.shipping_labels),
        ("discount", rules.discount_labels),
        ("subtotal", rules.subtotal_labels),
        ("item_total", rules.item_total_labels),
    )
    found: dict[str, Money] = {}
    used: set[int] = set()
    for index, line in enumerate(lines):
        if not line or index in used:
            continue
        for kind, labels in groups:
            hit = _match_labels(line, labels)
            if not hit:
                continue
            label, rest = hit
            if kind == "shipping" and re.match(r"^(address|to|date)\b", rest, re.IGNORECASE):
                continue
            money = _money_near(lines, index, rest)
            if money is None:
                continue
            amount = money.amount
            if kind == "discount" and amount > 0:
                amount = -amount
            found[kind] = Money(
                amount=amount,
                currency=money.currency,
                raw=money.raw,
                symbol=money.symbol,
            )
            found[kind + "_label"] = label  # type: ignore[assignment]
            used.add(index)
            if not parse_money(rest) and index + 1 < len(lines):
                used.add(index + 1)
            break
    return found, used


def _cross_check(summary: dict[str, Money]) -> bool | None:
    order_total = summary.get("order_total")
    if order_total is None or not isinstance(order_total, Money):
        return None
    checked = False
    subtotal = summary.get("subtotal")
    shipping = summary.get("shipping")
    item_total = summary.get("item_total")
    discount = summary.get("discount")
    if isinstance(subtotal, Money) and isinstance(shipping, Money):
        checked = True
        if abs((subtotal.amount + shipping.amount) - order_total.amount) > Decimal("0.02"):
            return False
    if isinstance(item_total, Money) and isinstance(discount, Money) and isinstance(subtotal, Money):
        checked = True
        if abs((item_total.amount + discount.amount) - subtotal.amount) > Decimal("0.02"):
            return False
    if not checked:
        return None
    return True


def _find_date(lines: list[str], labels: list[str], day_first: bool, skip: set[int]) -> tuple | None:
    for index, line in enumerate(lines):
        if index in skip or not line:
            continue
        hit = _match_labels(line, labels)
        if not hit:
            continue
        label, rest = hit
        candidate = rest
        parsed = parse_date(candidate, day_first=day_first) if candidate else None
        used = index
        if parsed is None and index + 1 < len(lines):
            parsed = parse_date(lines[index + 1], day_first=day_first)
            used = index + 1
        if parsed is not None:
            return parsed, used, label
    return None


def _order_number_on_line(line: str, rules: RuleSet) -> str | None:
    hit = _match_labels(line, rules.order_number_labels)
    if hit:
        identifier = _identifier(hit[1])
        if identifier:
            return identifier
    match = re.search(r"\border\s*#\s*([A-Za-z0-9][A-Za-z0-9\-/]{3,})", line, re.IGNORECASE)
    if match and re.search(r"\d", match.group(1)):
        return match.group(1)
    return None


def _order_number(lines: list[str], rules: RuleSet) -> tuple[str, str] | None:
    for line in lines:
        if not line:
            continue
        identifier = _order_number_on_line(line, rules)
        if identifier:
            hit = _match_labels(line, rules.order_number_labels)
            return identifier, hit[0] if hit else "order #"
    return None


def find_order_numbers(text: str, rules: RuleSet) -> list[str]:
    """Every distinct order or invoice number on a page, in reading order."""
    found: list[str] = []
    for line in _lines(text):
        identifier = _order_number_on_line(line, rules) if line else None
        if identifier and identifier not in found:
            found.append(identifier)
    return found


def page_invoice_kind(text: str, rules: RuleSet) -> str:
    """none, one, or many. Many means the page must not be merged into one invoice."""
    numbers = find_order_numbers(text, rules)
    if len(numbers) > 1:
        return "many"
    if numbers:
        return "one"
    for line in _lines(text):
        if line and _match_labels(line, rules.order_total_labels):
            return "one"
    return "none"


def _header_website(lines: list[str], rules: RuleSet) -> str | None:
    stop = {word.lower() for word in rules.header_stoplist}
    seen = 0
    for line in lines:
        if not line:
            continue
        seen += 1
        if seen > 5:
            break
        if line.lower() in stop:
            continue
        if re.fullmatch(r"[A-Za-z][A-Za-z0-9]{3,40}", line):
            return line
    return None


def _website(text: str, lines: list[str], rules: RuleSet) -> tuple[str, float, str] | None:
    for index, line in enumerate(lines):
        hit = _match_labels(line, rules.website_labels)
        if not hit:
            continue
        candidate = hit[1]
        if not candidate and index + 1 < len(lines):
            candidate = lines[index + 1]
        cleaned = _clean_website(candidate)
        if cleaned:
            return cleaned, 0.97, hit[0]
    url = re.search(r"etsy\.com/shop/([A-Za-z0-9]+)", text, re.IGNORECASE)
    if url:
        return url.group(1), 0.95, "etsy shop url"
    host = re.search(r"https?://(?:www\.)?([a-z0-9-]+)\.[a-z]{2,}", text, re.IGNORECASE)
    if host and host.group(1).lower() not in {"etsy", "amazon", "ebay"}:
        return host.group(1), 0.8, "website url"
    header = _header_website(lines, rules)
    if header:
        return header, 0.9, "document header"
    return None


def _apply_currency(order: dict, key: str, detection, warnings: list[str], seen: set[str]) -> None:
    if detection.ambiguous:
        if detection.source and detection.source not in seen:
            warnings.append(detection.source)
            seen.add(detection.source)
        return
    if detection.code:
        _put(order, key, detection.code, detection.confidence, detection.source)


def _is_section_line(line: str) -> bool:
    lowered = line.lower()
    return any(lowered.startswith(hint) for hint in _SECTION_HINTS)


def _address_block(lines: list[str], rules: RuleSet) -> list[str]:
    for index, line in enumerate(lines):
        hit = _match_labels(line, rules.address_labels)
        if not hit:
            continue
        label, rest = hit
        if re.match(r"(name|country|state|city|address|pin|postal|zip)\b", rest, re.IGNORECASE):
            continue
        block: list[str] = []
        if rest and not _is_section_line(rest):
            block.append(rest)
        for follow in lines[index + 1 : index + 10]:
            if not follow:
                if block:
                    break
                continue
            if _is_section_line(follow):
                break
            block.append(follow)
            if canonical_country(follow):
                break
        if block:
            return block
    return []


def _explicit_buyer_fields(lines: list[str]) -> dict[str, str]:
    found: dict[str, str] = {}
    mapping = {
        "buyer_name": ["buyer name", "customer name", "recipient"],
        "buyer_country": ["buyer country", "country"],
        "buyer_state": ["buyer state", "state", "province"],
        "buyer_city": ["buyer city", "city", "town"],
        "buyer_address": ["buyer address", "street address", "address"],
        "pin_code": ["pin code", "postal code", "postcode", "zip code", "zip"],
    }
    for line in lines:
        for key, labels in mapping.items():
            hit = _match_labels(line, labels)
            if not hit or not hit[1]:
                continue
            value = hit[1].strip()
            if key == "buyer_country":
                canon = canonical_country(value)
                found[key] = canon or value
            elif key == "pin_code":
                uk = re.search(r"\b([A-Z]{1,2}\d[A-Z\d]?)\s*(\d[A-Z]{2})\b", value, re.IGNORECASE)
                found[key] = (uk.group(1) + uk.group(2)).upper() if uk else value.replace(" ", "")
            else:
                found[key] = value
    return found


def _labeled_int(lines: list[str], labels: list[str]) -> tuple[int, str] | None:
    for line in lines:
        hit = _match_labels(line, labels)
        if not hit or not hit[1]:
            continue
        match = re.search(r"\d+", hit[1])
        if match:
            return int(match.group(0)), hit[0]
    return None


def _window(lines: list[str], start: int, end: int, summary_lines: set[int]) -> list[tuple[int, str]]:
    collected = []
    for index in range(max(0, start), min(len(lines), end)):
        if index in summary_lines or not lines[index]:
            continue
        collected.append((index, lines[index]))
    return collected


def _items(lines: list[str], rules: RuleSet, summary: dict[str, Money], summary_lines: set[int]) -> list[dict]:
    sku_hits: list[tuple[int, str, str]] = []
    for index, line in enumerate(lines):
        hit = _match_labels(line, rules.sku_labels)
        if not hit:
            continue
        code = hit[1].split()[0].strip(".,;:") if hit[1] else ""
        if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9\-_/.]{2,}", code):
            sku_hits.append((index, code, hit[0]))

    if not sku_hits:
        return _items_without_sku(lines, rules, summary, summary_lines)

    items = []
    for position, (index, code, source) in enumerate(sku_hits):
        nxt = sku_hits[position + 1][0] if position + 1 < len(sku_hits) else min(len(lines), index + 12)
        end = nxt
        for cursor in range(index + 1, nxt):
            if cursor in summary_lines:
                end = cursor
                break
        # Look backward only for the first item, and stop at a blank line so the
        # previous product's price is never reused.
        start = index
        if position == 0:
            steps = 0
            cursor = index - 1
            while cursor >= 0 and steps < 4:
                if not lines[cursor] or cursor in summary_lines:
                    break
                start = cursor
                steps += 1
                cursor -= 1
        window = _window(lines, start, end, summary_lines)
        window_lines = [line for _, line in window]
        item = _empty_item()
        _put(item, "item_code", code, 0.96, source)
        stop_before = sku_hits[position - 1][0] if position > 0 else -1
        title = _product_title_before_sku(lines, index, stop_before)
        if title:
            _put(item, "title", title, 0.85, "product lines above item code")
        isbn = isbn_from_sku(code)
        explicit_isbn = _isbn_in_lines(window_lines, rules)
        if explicit_isbn:
            _put(item, "isbn", explicit_isbn[0], explicit_isbn[1], explicit_isbn[2])
        elif isbn:
            _put(item, "isbn", isbn, 0.93, "13-digit number at the end of the item code")

        item_id = _labeled_value(window_lines, rules.item_id_labels)
        if item_id:
            _put(item, "order_item_id", item_id[0], 0.95, item_id[1])

        qty = _labeled_int(window_lines, rules.qty_labels)
        if qty:
            _put(item, "qty", qty[0], 0.96, qty[1])

        price = _price_in_window(window_lines, rules)
        if price:
            _put(item, "item_price", quantize_money(price[0].amount), price[1], price[2])
        times = _quantity_times_price(window_lines)
        if times:
            count, money = times
            if item.get("qty") in (None, ""):
                _put(item, "qty", count, 0.95, "quantity x price")
            if item.get("item_price") in (None, "") or item["sources"].get("item_price") == "amount beside item":
                _put(item, "item_price", quantize_money(money.amount), 0.95, "quantity x price")
        items.append(item)

    return items


def _title_stop_line(text: str) -> bool:
    """True when this line is invoice structure, not part of the product name."""
    if not text or parse_money(text):
        return True
    if re.match(r"^\d+\s*[x×]\b", text, re.IGNORECASE):
        return True
    if re.match(r"^\d+\s+items?\b", text, re.IGNORECASE):
        return True
    if re.match(
        r"^(?:sku|item code|quantity|qty|price|isbn|author|order|shop|payment|tax|delivery|shipping|subtotal|discount)\b",
        text,
        re.IGNORECASE,
    ):
        return True
    if _is_section_line(text):
        return True
    if canonical_country(text):
        return True
    return False


def _join_title_parts(parts: list[str]) -> str:
    joined = " ".join(part.strip() for part in parts if part and part.strip())
    joined = re.sub(r"\s+", " ", joined).strip()
    # Keep a space before a bracketed edition when the main title and the bracket
    # were on separate lines: "...Chesteron [Premium Leather Bound]"
    joined = re.sub(r"\s+\[", " [", joined)
    joined = re.sub(r"\[\s+", "[", joined)
    joined = re.sub(r"\s+\]", "]", joined)
    return joined


def _product_title_before_sku(lines: list[str], sku_index: int, stop_before: int = -1) -> str:
    """Join every consecutive product-name line above the SKU into one Title."""
    parts: list[str] = []
    for cursor in range(sku_index - 1, stop_before, -1):
        text = lines[cursor].strip()
        if not text:
            if parts:
                break
            continue
        if _title_stop_line(text):
            break
        if len(text) > 180:
            break
        parts.append(text)
        if len(parts) >= 8:
            break
    if not parts:
        return ""
    parts.reverse()
    return _join_title_parts(parts)


def _labeled_text(lines: list[str], labels: list[str]) -> tuple[str, str] | None:
    for line in lines:
        hit = _match_labels(line, labels)
        if hit and hit[1]:
            return hit[1].strip(" ."), hit[0]
    return None


def _isbn_in_lines(lines: list[str], rules: RuleSet) -> tuple[str, float, str] | None:
    for line in lines:
        hit = _match_labels(line, rules.isbn_labels)
        if not hit or not hit[1]:
            continue
        valid = normalize_isbn(hit[1])
        if valid:
            return valid, 0.97, hit[0]
        raw = re.sub(r"[^0-9Xx]", "", hit[1])
        if raw:
            return raw.upper(), 0.4, hit[0]
    return None


def _labeled_value(lines: list[str], labels: list[str]) -> tuple[str, str] | None:
    for line in lines:
        hit = _match_labels(line, labels)
        if hit and hit[1]:
            token = hit[1].split()[0].strip(".,;:")
            if token:
                return token, hit[0]
    return None


def _quantity_times_price(lines: list[str]) -> tuple[int, Money] | None:
    """Etsy receipts write the line as '1 x £71.54'."""
    pattern = re.compile(r"^(\d+)\s*[x×]\s+(.+)$", re.IGNORECASE)
    for line in lines:
        match = pattern.match(line.strip())
        if not match:
            continue
        money = parse_money(match.group(2)) or parse_money(line)
        if money and money.amount >= 0:
            return int(match.group(1)), money
    return None


def _item_count(lines: list[str]) -> int | None:
    for line in lines:
        match = re.fullmatch(r"(\d+)\s+items?", line.strip(), re.IGNORECASE)
        if match:
            return int(match.group(1))
    return None


def _price_in_window(lines: list[str], rules: RuleSet) -> tuple[Money, float, str] | None:
    for line in lines:
        hit = _match_labels(line, rules.price_labels)
        if not hit:
            continue
        money = parse_money(hit[1]) or parse_money(line)
        if money and money.amount >= 0:
            return money, 0.96, hit[0]
    amounts = [(line, parse_money(line)) for line in lines]
    amounts = [(line, money) for line, money in amounts if money and money.amount > 0]
    if len(amounts) == 1:
        return amounts[0][1], 0.84, "amount beside item"
    return None


def _clear_item_price(item: dict) -> None:
    item["item_price"] = None
    item.get("confidence", {}).pop("item_price", None)
    item.get("sources", {}).pop("item_price", None)


def _extended_price(item: dict) -> Decimal | None:
    price = item.get("item_price")
    if not isinstance(price, Decimal):
        return None
    qty = item.get("qty")
    count = qty if isinstance(qty, int) and qty > 0 else 1
    return price * Decimal(count)


def _assign_item_price_from_subtotal(items: list[dict], summary: dict, warnings: list[str]) -> None:
    """Prefer Subtotal, then Item total. Never use Order total or Delivery total."""
    subtotal = summary.get("subtotal")
    item_total = summary.get("item_total")
    if isinstance(subtotal, Money):
        money = subtotal
        label = summary.get("subtotal_label")
        source = str(label) if isinstance(label, str) else "subtotal"
    elif isinstance(item_total, Money):
        money = item_total
        label = summary.get("item_total_label")
        source = str(label) if isinstance(label, str) else "item total"
    else:
        for item in items:
            _clear_item_price(item)
        warnings.append(
            "No Subtotal or Item total was found, so ItemPrice was left blank."
        )
        return

    amount = quantize_money(money.amount)
    if len(items) == 1:
        _put(items[0], "item_price", amount, 0.97, source)
        return

    # One summary amount covers every product. Keep each line's own labeled price
    # only when those prices add up to that amount. Otherwise leave them blank.
    line_sources = {"unit price", "item price", "price each", "price", "quantity x price"}
    extended = [_extended_price(item) for item in items]
    sources = [str(item.get("sources", {}).get("item_price", "")).lower() for item in items]
    matched = (
        all(name in line_sources for name in sources)
        and all(value is not None for value in extended)
        and abs(sum(extended, Decimal("0")) - money.amount) <= Decimal("0.02")
    )
    if matched:
        return
    for item in items:
        _clear_item_price(item)
    warnings.append(
        f"The {source} covers more than one item and does not match their prices, so ItemPrice was left blank."
    )


def _items_without_sku(
    lines: list[str], rules: RuleSet, summary: dict[str, Money], summary_lines: set[int]
) -> list[dict]:
    """A single editable row when the invoice has prices but no SKU label."""
    item = _empty_item()
    body = [line for index, line in enumerate(lines) if index not in summary_lines and line]
    qty = _labeled_int(body, rules.qty_labels)
    if qty:
        _put(item, "qty", qty[0], 0.9, qty[1])
    price = _price_in_window(body, rules)
    if price and price[2] != "amount beside item":
        _put(item, "item_price", quantize_money(price[0].amount), price[1], price[2])
    explicit_isbn = _isbn_in_lines(body, rules)
    if explicit_isbn:
        _put(item, "isbn", explicit_isbn[0], explicit_isbn[1], explicit_isbn[2])
    item_id = _labeled_value(body, rules.item_id_labels)
    if item_id:
        _put(item, "order_item_id", item_id[0], 0.9, item_id[1])
    if any(item.get(key) not in (None, "") for key in ITEM_KEYS):
        return [item]
    return []


def parse_invoice_text(text: str, rules: RuleSet) -> tuple[dict, list[dict], list[str]]:
    lines = _lines(text)
    order = _empty_order()
    warnings: list[str] = []

    number = _order_number(lines, rules)
    if number:
        _put(order, "order_no", number[0], 0.97, number[1])

    website = _website(text, lines, rules)
    if website:
        _put(order, "website_name", website[0], website[1], website[2])

    skip: set[int] = set()
    ship = _find_date(lines, rules.ship_date_labels, rules.day_first, skip)
    if ship:
        _put(order, "ship_date", ship[0].isoformat(), 0.97, ship[2])
        skip.add(ship[1])
    purchase = _find_date(lines, rules.purchase_date_labels, rules.day_first, skip)
    if purchase:
        _put(order, "purchase_date", purchase[0].isoformat(), 0.97, purchase[2])
        skip.add(purchase[1])
    delivery = _find_date(lines, rules.delivery_date_labels, rules.day_first, skip)
    if delivery:
        _put(order, "delivery_date", delivery[0].isoformat(), 0.95, delivery[2])

    block = _address_block(lines, rules)
    if block:
        parsed = parse_address_block(block)
        for key, value in parsed.items():
            if value:
                _put(order, key, value, 0.92, "ship-to block")
    for key, value in _explicit_buyer_fields(lines).items():
        if value:
            _put(order, key, value, 0.97, "labeled buyer field")

    summary, summary_lines = _summary(lines, rules)
    order_total = summary.get("order_total")
    noted: set[str] = set()
    if isinstance(order_total, Money):
        label = summary.get("order_total_label")
        source = str(label) if isinstance(label, str) else "order total"
        _put(order, "purchase_price", quantize_money(order_total.amount), 0.97, source)
        check = _cross_check(summary)
        if check is True:
            order["confidence"]["purchase_price"] = 0.99
        elif check is False:
            order["confidence"]["purchase_price"] = 0.45
            warnings.append("Order total does not match the item, discount, and delivery lines.")
        _apply_currency(order, "purchase_currency", currency_for_amount(order_total, text), warnings, noted)
    else:
        warnings.append("No order total was found, so purchase price was left blank.")

    _apply_currency(order, "currency", detect_currency(text), warnings, noted)

    shipping = summary.get("shipping")
    if isinstance(shipping, Money):
        label = summary.get("shipping_label")
        _put(
            order,
            "shipping_price",
            quantize_money(abs(shipping.amount)),
            0.95,
            str(label) if isinstance(label, str) else "shipping",
        )

    items = _items(lines, rules, summary, summary_lines)
    labeled_qty = _labeled_int(lines, rules.order_qty_labels)
    counted = _item_count(lines)
    item_qtys = [item["qty"] for item in items if isinstance(item.get("qty"), int)]
    if labeled_qty:
        _put(order, "order_qty", labeled_qty[0], 0.96, labeled_qty[1])
        if item_qtys and sum(item_qtys) != labeled_qty[0]:
            order["confidence"]["order_qty"] = 0.5
            warnings.append("Labeled order quantity does not match the sum of item quantities.")
    elif counted is not None:
        _put(order, "order_qty", counted, 0.95, "item count")
        if item_qtys and sum(item_qtys) != counted:
            order["confidence"]["order_qty"] = 0.5
            warnings.append("The item count does not match the sum of item quantities.")
    elif item_qtys and len(item_qtys) == len(items):
        _put(order, "order_qty", sum(item_qtys), 0.94, "sum of item quantities")

    if not items:
        items = [_empty_item()]
        warnings.append("No product lines were found. One blank row was kept for review.")

    _assign_item_price_from_subtotal(items, summary, warnings)
    _capture_page_notes(lines, order, items)
    _mirror_recipient(order)
    _warn_for_blank_targets(order, items, warnings)
    return order, items, warnings


def _warn_for_blank_targets(order: dict, items: list[dict], warnings: list[str]) -> None:
    """Missing state, postal code, or ISBN is a note. It does not stop the Excel file."""
    if not order.get("buyer_state"):
        warnings.append("Buyer state was not found on the invoice, so BuyerState was left blank.")
    if not order.get("pin_code"):
        warnings.append("Buyer postal code was not found on the invoice, so BuyerPostalCode was left blank.")
    if any(not item.get("isbn") for item in items):
        warnings.append("ISBN was not found on the invoice, so ISBNNo was left blank.")


_NOTE_LABELS = (
    ("customer_remarks", ["customer remarks", "gift message", "message to seller", "order notes", "notes", "remarks"]),
    ("vat_type", ["vat type", "tax type"]),
    ("vat_no", ["vat no", "vat number", "vat registration", "gstin", "tax id"]),
    ("field1", ["field 1", "field1"]),
    ("field2", ["field 2", "field2"]),
    ("field3", ["field 3", "field3"]),
    ("field4", ["field 4", "field4"]),
)


def _capture_page_notes(lines: list[str], order: dict, items: list[dict]) -> None:
    for key, labels in _NOTE_LABELS:
        found = _labeled_text(lines, labels)
        if found and not order.get(key):
            _put(order, key, found[0], 0.9, found[1])
    author = _labeled_text(lines, ["author", "written by"])
    if author:
        for item in items:
            if not item.get("author"):
                _put(item, "author", author[0], 0.9, author[1])


def _mirror_recipient(order: dict) -> None:
    """When the invoice has one person, the buyer and the recipient are the same."""
    pairs = (
        ("recipient_name", "buyer_name"),
        ("recipient_address1", "buyer_address1"),
        ("recipient_address2", "buyer_address2"),
        ("recipient_address3", "buyer_address3"),
        ("recipient_email", "buyer_email"),
        ("recipient_pin_code", "pin_code"),
        ("recipient_phone", "buyer_phone"),
        ("recipient_country", "buyer_country"),
        ("recipient_state", "buyer_state"),
        ("recipient_city", "buyer_city"),
    )
    if any(order.get(dest) for dest, _source in pairs):
        return
    for dest, source in pairs:
        value = order.get(source)
        if value not in (None, ""):
            confidence = order.get("confidence", {}).get(source, 0.9)
            _put(order, dest, value, confidence, "same as buyer")
