"""USAspending.gov award search (historical layer).

Uses the public spending_by_award endpoint. No API key is needed.
Docs: https://api.usaspending.gov/docs/endpoints
"""

from __future__ import annotations

import time
from datetime import date

import requests

API_URL = "https://api.usaspending.gov/api/v2/search/spending_by_award/"
AWARD_PAGE = "https://www.usaspending.gov/award/{}"

# Contract award types: BPA call, purchase order, delivery order, definitive contract.
CONTRACT_TYPES = ["A", "B", "C", "D"]

# USAspending's earliest supported search date.
EARLIEST_DATE = "2007-10-01"

FIELDS = [
    "Award ID",
    "Recipient Name",
    "Recipient UEI",
    "Award Amount",
    "Description",
    "Start Date",
    "End Date",
    "Awarding Agency",
    "Awarding Sub Agency",
    "NAICS",
    "PSC",
    "generated_internal_id",
]

PAGE_SIZE = 100  # API maximum


def build_filters(
    since: str,
    until: str,
    naics: list[str] | None = None,
    psc: list[str] | None = None,
    agency: str | None = None,
    recipient: str | None = None,
    keywords: list[str] | None = None,
) -> dict:
    """Build the filters object for spending_by_award.

    Note: USAspending still labels the Department of War as
    "Department of Defense" in its data, so filter on that name.
    """
    filters: dict = {
        "award_type_codes": CONTRACT_TYPES,
        "time_period": [{"start_date": max(since, EARLIEST_DATE), "end_date": until}],
    }
    if naics:
        filters["naics_codes"] = list(naics)
    if psc:
        filters["psc_codes"] = list(psc)
    if agency:
        filters["agencies"] = [{"type": "awarding", "tier": "toptier", "name": agency}]
    if recipient:
        filters["recipient_search_text"] = [recipient]
    if keywords:
        filters["keywords"] = list(keywords)
    return filters


def _code(value) -> str:
    if isinstance(value, dict):
        return value.get("code") or ""
    return value or ""


def normalize(row: dict) -> dict:
    """Flatten one API result into a CSV-ready record."""
    internal_id = row.get("generated_internal_id") or ""
    return {
        "award_id": row.get("Award ID") or "",
        "recipient": row.get("Recipient Name") or "",
        "recipient_uei": row.get("Recipient UEI") or "",
        "amount": float(row.get("Award Amount") or 0),
        "start_date": row.get("Start Date") or "",
        "end_date": row.get("End Date") or "",
        "agency": row.get("Awarding Agency") or "",
        "sub_agency": row.get("Awarding Sub Agency") or "",
        "naics": _code(row.get("NAICS")),
        "psc": _code(row.get("PSC")),
        "description": (row.get("Description") or "").strip(),
        "url": AWARD_PAGE.format(internal_id) if internal_id else "",
    }


def search_awards(
    filters: dict,
    max_records: int = 1000,
    sort: str = "Award Amount",
    session: requests.Session | None = None,
    pause: float = 0.2,
) -> tuple[list[dict], bool]:
    """Page through award results.

    Returns (records, capped). capped is True when more results existed
    than max_records allowed.
    """
    http = session or requests.Session()
    records: list[dict] = []
    page = 1
    while len(records) < max_records:
        body = {
            "filters": filters,
            "fields": FIELDS,
            "page": page,
            "limit": PAGE_SIZE,
            "sort": sort,
            "order": "desc",
        }
        resp = http.post(API_URL, json=body, timeout=60)
        resp.raise_for_status()
        data = resp.json()
        results = data.get("results") or []
        records.extend(normalize(r) for r in results)
        has_next = bool((data.get("page_metadata") or {}).get("hasNext"))
        if not has_next or not results:
            return records[:max_records], len(records) > max_records
        page += 1
        if pause:
            time.sleep(pause)
    return records[:max_records], True


def ending_within(records: list[dict], start: date, end: date) -> list[dict]:
    """Keep awards whose current end date falls between start and end."""
    keep = []
    for rec in records:
        try:
            end_date = date.fromisoformat(rec["end_date"][:10])
        except (KeyError, ValueError):
            continue
        if start <= end_date <= end:
            keep.append(rec)
    return sorted(keep, key=lambda r: r["end_date"])
