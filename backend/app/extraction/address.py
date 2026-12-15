"""Buyer blocks are read as labeled text, never by fixed page coordinates."""

from __future__ import annotations

import re

_UK_POSTCODE = re.compile(r"\b([A-Z]{1,2}\d[A-Z\d]?)\s*(\d[A-Z]{2})\b", re.IGNORECASE)
_STREET = re.compile(r"^(?:\d+|po box|p\.?o\.?|flat|apt|apartment|suite|unit)\b", re.IGNORECASE)
_CONTACT = re.compile(r"@|\b(?:phone|tel|mobile|email)\b|\+\d{6,}", re.IGNORECASE)
_EMAIL = re.compile(r"[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}", re.IGNORECASE)
_PHONE = re.compile(r"(?:\+\d[\d\s().-]{6,}\d)|(?:\b\d[\d\s().-]{7,}\d\b)")

US_STATES = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID", "IL", "IN", "IA",
    "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
    "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT",
    "VA", "WA", "WV", "WI", "WY", "DC",
}
CA_PROVINCES = {
    "AB", "BC", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT",
}

# English country names we are willing to recognise as a country line.
_COUNTRY_CANON = {
    "united kingdom": "United Kingdom",
    "uk": "United Kingdom",
    "u.k.": "United Kingdom",
    "great britain": "United Kingdom",
    "gb": "United Kingdom",
    "united states": "United States",
    "united states of america": "United States",
    "usa": "United States",
    "us": "United States",
    "u.s.a.": "United States",
    "canada": "Canada",
    "australia": "Australia",
    "ireland": "Ireland",
    "germany": "Germany",
    "france": "France",
    "india": "India",
    "netherlands": "Netherlands",
    "the netherlands": "Netherlands",
    "spain": "Spain",
    "italy": "Italy",
    "new zealand": "New Zealand",
    "singapore": "Singapore",
    "united arab emirates": "United Arab Emirates",
    "uae": "United Arab Emirates",
    "switzerland": "Switzerland",
    "sweden": "Sweden",
    "norway": "Norway",
    "denmark": "Denmark",
    "belgium": "Belgium",
    "austria": "Austria",
    "portugal": "Portugal",
    "poland": "Poland",
    "japan": "Japan",
    "china": "China",
    "hong kong": "Hong Kong",
    "south africa": "South Africa",
    "brazil": "Brazil",
    "mexico": "Mexico",
    "finland": "Finland",
    "greece": "Greece",
    "czech republic": "Czech Republic",
    "czechia": "Czechia",
    "romania": "Romania",
    "hungary": "Hungary",
    "scotland": "Scotland",
    "wales": "Wales",
    "northern ireland": "Northern Ireland",
    "england": "England",
    "pakistan": "Pakistan",
    "bangladesh": "Bangladesh",
    "sri lanka": "Sri Lanka",
    "malaysia": "Malaysia",
    "indonesia": "Indonesia",
    "philippines": "Philippines",
    "thailand": "Thailand",
    "vietnam": "Vietnam",
    "south korea": "South Korea",
    "korea": "Korea",
    "taiwan": "Taiwan",
    "israel": "Israel",
    "turkey": "Turkey",
    "türkiye": "Turkey",
    "saudi arabia": "Saudi Arabia",
    "qatar": "Qatar",
    "kuwait": "Kuwait",
    "oman": "Oman",
    "bahrain": "Bahrain",
    "egypt": "Egypt",
    "nigeria": "Nigeria",
    "kenya": "Kenya",
    "argentina": "Argentina",
    "chile": "Chile",
    "colombia": "Colombia",
    "peru": "Peru",
}


def canonical_country(value: str) -> str | None:
    key = " ".join(value.strip().strip(".").split()).lower()
    return _COUNTRY_CANON.get(key)


def _is_street(line: str) -> bool:
    return bool(_STREET.match(line.strip()))


def _country_kind(country: str) -> str:
    if country == "United States":
        return "us"
    if country == "Canada":
        return "ca"
    if country in {"United Kingdom", "England", "Scotland", "Wales", "Northern Ireland"}:
        return "uk"
    return ""


def _normalize_line(line: str) -> str:
    text = line.replace("\u00a0", " ").replace("\u2013", "-").replace("\u2014", "-")
    text = text.replace("\u201a", ",").replace("\uff0c", ",")
    return re.sub(r"\s+", " ", text).strip(" ,")


def _split_city(before: str) -> tuple[str, str]:
    """City is the text beside the region. An earlier comma-separated piece stays a street."""
    text = before.strip(" ,")
    if not text:
        return "", ""
    if "," in text:
        street, city = text.rsplit(",", 1)
        return city.strip(" ,"), street.strip(" ,")
    return text, ""


def _match_us(row: str) -> tuple[str, str, str, str] | None:
    match = re.search(r"(?:([A-Za-z]{2})\s+)?(\d{5}(?:-\d{4})?)$", row)
    if not match:
        return None
    state = (match.group(1) or "").upper()
    if state:
        if state not in US_STATES:
            return None
    elif not re.fullmatch(r"\d{5}(?:-\d{4})?", row):
        return None
    city, street = _split_city(row[: match.start()])
    return city, state, match.group(2), street


def _match_ca(row: str) -> tuple[str, str, str, str] | None:
    match = re.search(
        r"(?:([A-Za-z]{2})\s+)?([A-Za-z]\d[A-Za-z])\s*-?\s*(\d[A-Za-z]\d)$",
        row,
        re.IGNORECASE,
    )
    if not match:
        return None
    state = (match.group(1) or "").upper()
    postal_at = match.start(2)
    if state and state not in CA_PROVINCES:
        state = ""
    elif state:
        postal_at = match.start(1)
    elif match.start(2) > 0 and row[match.start(2) - 1].isalnum():
        return None
    city, street = _split_city(row[:postal_at])
    pin = (match.group(2) + match.group(3)).upper()
    return city, state, pin, street


def _match_uk(row: str) -> tuple[str, str, str, str] | None:
    match = _UK_POSTCODE.search(row)
    if not match or match.end() != len(row):
        return None
    city, street = _split_city(row[: match.start()])
    return city, "", (match.group(1) + match.group(2)).upper(), street


def _match_locality(row: str, country: str) -> tuple[str, str, str, str, str] | None:
    kind = _country_kind(country)
    checks = []
    if kind in {"", "us"}:
        checks.append(("us", _match_us))
    if kind in {"", "ca"}:
        checks.append(("ca", _match_ca))
    if kind in {"", "uk"}:
        checks.append(("uk", _match_uk))
    for name, checker in checks:
        hit = checker(row)
        if hit:
            city, state, pin, street = hit
            return city, state, pin, street, name
    return None


def _is_region(value: str, kind: str) -> str:
    token = value.strip().upper()
    if not re.fullmatch(r"[A-Z]{2}", token):
        return ""
    if kind == "us" and token in US_STATES:
        return token
    if kind == "ca" and token in CA_PROVINCES:
        return token
    if kind == "uk":
        return ""
    if kind == "" and token in US_STATES | CA_PROVINCES:
        return token
    return ""


def _peel_region(text: str, kind: str) -> tuple[str, str] | None:
    stripped = text.strip(" ,")
    region = _is_region(stripped, kind)
    if region:
        return "", region
    match = re.fullmatch(r"(.+?)(?:,\s*|\s+)([A-Za-z]{2})", stripped)
    if not match:
        return None
    region = _is_region(match.group(2), kind)
    if not region:
        return None
    return match.group(1).strip(" ,"), region


def parse_address_block(lines: list[str]) -> dict[str, str]:
    rows = [_normalize_line(line) for line in lines if line and line.strip()]
    email = ""
    phone = ""
    kept_rows: list[str] = []
    for row in rows:
        found_email = _EMAIL.search(row)
        if found_email and not email:
            email = found_email.group(0)
        found_phone = _PHONE.search(row)
        if found_phone and (_CONTACT.search(row) or row.strip().startswith("+")) and not phone:
            phone = re.sub(r"\s+", " ", found_phone.group(0)).strip()
        if not _CONTACT.search(row):
            kept_rows.append(row)
    rows = kept_rows

    country = ""
    kept: list[str] = []
    for row in rows:
        recognised = canonical_country(row)
        if recognised:
            country = recognised
            break
        kept.append(row)
    rows = kept

    pin = ""
    state = ""
    city = ""
    consumed: set[int] = set()
    for index in range(len(rows) - 1, -1, -1):
        hit = _match_locality(rows[index], country)
        if not hit:
            continue
        city, state, pin, street, kind = hit
        if street:
            rows[index] = street
        else:
            consumed.add(index)
        cursor = index - 1
        if not state or not city:
            if cursor >= 0:
                peeled = _peel_region(rows[cursor], kind)
                if peeled is not None:
                    extra_city, extra_state = peeled
                    if not state and extra_state:
                        state = extra_state
                    if not city and extra_city and not _is_street(extra_city):
                        city = extra_city
                    if extra_state or extra_city:
                        consumed.add(cursor)
                        cursor -= 1
                elif not city and not _is_street(rows[cursor]) and not canonical_country(rows[cursor]):
                    city = rows[cursor]
                    consumed.add(cursor)
                    cursor -= 1
        if not city and cursor >= 0 and not _is_street(rows[cursor]) and not canonical_country(rows[cursor]):
            city = rows[cursor]
            consumed.add(cursor)
        break

    remaining = [row for index, row in enumerate(rows) if index not in consumed]
    name = ""
    address_lines: list[str] = []
    if remaining:
        if _is_street(remaining[0]):
            address_lines = remaining
        else:
            name = remaining[0]
            address_lines = remaining[1:]

    address_parts = address_lines[:3]
    return {
        "buyer_name": name,
        "buyer_email": email,
        "buyer_phone": phone,
        "buyer_address": ", ".join(address_parts),
        "buyer_address1": address_parts[0] if len(address_parts) > 0 else "",
        "buyer_address2": address_parts[1] if len(address_parts) > 1 else "",
        "buyer_address3": address_parts[2] if len(address_parts) > 2 else "",
        "buyer_city": _readable_place(city),
        "buyer_state": state,
        "buyer_country": country,
        "pin_code": pin,
    }


def _readable_place(value: str) -> str:
    """Turn an all-caps place name such as ROMFORD into Romford."""
    if value.isupper() and any(character.isalpha() for character in value):
        return value.title()
    return value
