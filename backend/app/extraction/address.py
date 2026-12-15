"""Buyer blocks are read as labeled text, never by fixed page coordinates."""

from __future__ import annotations

import re

_UK_POSTCODE = re.compile(r"\b([A-Z]{1,2}\d[A-Z\d]?)\s*(\d[A-Z]{2})\b", re.IGNORECASE)
_US_LINE = re.compile(
    r"^(?P<city>[A-Za-z][A-Za-z .'-]*?),\s*(?P<state>[A-Z]{2})\s+(?P<zip>\d{5}(?:-\d{4})?)$"
)
_CA_POSTCODE = re.compile(r"\b([A-Z]\d[A-Z])\s*(\d[A-Z]\d)\b", re.IGNORECASE)
_STREET = re.compile(r"^(?:\d+|po box|p\.?o\.?|flat|apt|apartment|suite|unit)\b", re.IGNORECASE)
_CONTACT = re.compile(r"@|\b(?:phone|tel|mobile|email)\b|\+\d{6,}", re.IGNORECASE)

US_STATES = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID", "IL", "IN", "IA",
    "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
    "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT",
    "VA", "WA", "WV", "WI", "WY", "DC",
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


def parse_address_block(lines: list[str]) -> dict[str, str]:
    rows = [re.sub(r"\s+", " ", line).strip(" ,") for line in lines if line and line.strip()]
    rows = [row for row in rows if not _CONTACT.search(row)]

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
    pin_index: int | None = None
    city_from_previous = False

    for index, row in enumerate(rows):
        us = _US_LINE.match(row)
        if us and us.group("state") in US_STATES:
            city = us.group("city").strip()
            state = us.group("state")
            pin = us.group("zip")
            pin_index = index
            break
        uk = _UK_POSTCODE.search(row)
        if uk:
            pin = (uk.group(1) + uk.group(2)).upper()
            before = row[: uk.start()].strip(" ,")
            after = row[uk.end() :].strip(" ,")
            if before and not canonical_country(before):
                city = before
            elif after and not canonical_country(after):
                city = after
            pin_index = index
            break
        canada = _CA_POSTCODE.search(row)
        if canada and country in {"Canada", ""}:
            pin = (canada.group(1) + canada.group(2)).upper()
            before = row[: canada.start()].strip(" ,")
            if before:
                city = before
            pin_index = index
            break

    if pin_index is not None and not city and pin_index > 0:
        previous = rows[pin_index - 1]
        if not _is_street(previous) and not canonical_country(previous):
            city = previous
            city_from_previous = True

    consumed: set[int] = set()
    if pin_index is not None:
        consumed.add(pin_index)
    if city_from_previous and pin_index is not None:
        consumed.add(pin_index - 1)

    remaining = [row for index, row in enumerate(rows) if index not in consumed]
    name = ""
    address_lines: list[str] = []
    if remaining:
        if _is_street(remaining[0]):
            address_lines = remaining
        else:
            name = remaining[0]
            address_lines = remaining[1:]

    return {
        "buyer_name": name,
        "buyer_address": ", ".join(address_lines),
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
