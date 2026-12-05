"""SAM.gov Contract Opportunities search (active layer).

Uses the public Get Opportunities API v2. Requires a SAM.gov API key,
read from the SAM_API_KEY environment variable.
Docs: https://open.gsa.gov/api/get-opportunities-public-api/
"""

from __future__ import annotations

import os
import re
from datetime import date, timedelta

import requests

API_URL = "https://api.sam.gov/opportunities/v2/search"

# Notice type codes accepted by the ptype parameter.
NOTICE_TYPES = {
    "r": "Sources Sought",
    "p": "Presolicitation",
    "o": "Solicitation",
    "k": "Combined Synopsis/Solicitation",
    "s": "Special Notice",
    "a": "Award Notice",
    "u": "Justification (J&A)",
    "i": "Intent to Bundle Requirements",
    "g": "Sale of Surplus Property",
}

# Where each notice sits in a pursuit pipeline.
STAGES = [
    ("Shape", "Sources Sought and RFIs: answer to shape the requirement"),
    ("Prepare", "Presolicitations and Industry Days: line up the team before the RFP"),
    ("Respond", "Solicitations: proposal window is open"),
    ("Watch", "Special notices and other announcements"),
    ("Closed", "Awards and justifications: feeds the historical layer"),
]

MAX_LIMIT = 1000  # API maximum per request


def stage_for(notice_type: str, title: str = "") -> str:
    """Map a SAM.gov notice type (and title) to a pipeline stage."""
    t = (notice_type or "").lower()
    name = (title or "").lower()
    if "sources sought" in t or "request for information" in name or re.search(r"\brfi\b", name):
        return "Shape"
    if "industry day" in name or "presolicitation" in t:
        return "Prepare"
    if "solicitation" in t:  # Solicitation and Combined Synopsis/Solicitation
        return "Respond"
    if "award" in t or "justification" in t:
        return "Closed"
    return "Watch"


def _fmt(d: date) -> str:
    return d.strftime("%m/%d/%Y")


def build_params(
    days: int = 30,
    naics: str | None = None,
    psc: str | None = None,
    types: list[str] | None = None,
    set_aside: str | None = None,
    organization: str | None = None,
    today: date | None = None,
) -> dict:
    """Build query parameters. The API allows at most a one-year posted range."""
    today = today or date.today()
    days = max(1, min(days, 364))
    params = {
        "postedFrom": _fmt(today - timedelta(days=days)),
        "postedTo": _fmt(today),
        "limit": MAX_LIMIT,
        "offset": 0,
    }
    if naics:
        params["ncode"] = naics
    if psc:
        params["ccode"] = psc
    if types:
        params["ptype"] = ",".join(types)
    if set_aside:
        params["typeOfSetAside"] = set_aside
    if organization:
        params["organizationName"] = organization
    return params


def _contact(poc: list | None) -> tuple[str, str]:
    for person in poc or []:
        if person.get("type") == "primary" or len(poc) == 1:
            return person.get("fullName") or person.get("fullname") or "", person.get("email") or ""
    return "", ""


def normalize(row: dict, today: date | None = None) -> dict:
    """Flatten one opportunity into a CSV-ready record."""
    today = today or date.today()
    deadline = (row.get("responseDeadLine") or row.get("reponseDeadLine") or "")[:10]
    days_left = ""
    if deadline:
        try:
            days_left = (date.fromisoformat(deadline) - today).days
        except ValueError:
            days_left = ""
    contact, email = _contact(row.get("pointOfContact"))
    title = (row.get("title") or "").strip()
    return {
        "stage": stage_for(row.get("type") or "", title),
        "notice_type": row.get("type") or "",
        "title": title,
        "solicitation_number": row.get("solicitationNumber") or "",
        "agency_path": row.get("fullParentPathName") or "",
        "posted": (row.get("postedDate") or "")[:10],
        "response_deadline": deadline,
        "days_left": days_left,
        "naics": row.get("naicsCode") or "",
        "psc": row.get("classificationCode") or "",
        "set_aside": row.get("typeOfSetAsideDescription") or "",
        "contact": contact,
        "contact_email": email,
        "url": row.get("uiLink") or "",
        "notice_id": row.get("noticeId") or "",
    }


def search_opportunities(
    params: dict,
    api_key: str | None = None,
    session: requests.Session | None = None,
    max_requests: int = 3,
) -> list[dict]:
    """Fetch opportunities, paging up to max_requests calls.

    Personal SAM.gov API keys have a low daily request limit, so each call
    asks for the maximum of 1000 records and paging stops early.
    """
    key = api_key or os.environ.get("SAM_API_KEY")
    if not key:
        raise SystemExit(
            "Set SAM_API_KEY to your SAM.gov public API key "
            "(SAM.gov > Account Details > Public API Key)."
        )
    http = session or requests.Session()
    rows: list[dict] = []
    query = dict(params)
    for _ in range(max_requests):
        resp = http.get(API_URL, params={**query, "api_key": key}, timeout=60)
        resp.raise_for_status()
        data = resp.json()
        batch = data.get("opportunitiesData") or []
        rows.extend(batch)
        total = int(data.get("totalRecords") or 0)
        if not batch or len(rows) >= total:
            break
        query["offset"] = int(query.get("offset", 0)) + 1
    return rows
