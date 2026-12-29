"""Unstop public API adapter (ported from freehire's MIT-licensed internal/ingest/sources/unstop.go).

robots.txt allows /api/public/* with Crawl-delay: 1. Returns jobs and internships inline
with full descriptions, organizations, locations, stipends/salaries, and deadlines.
"""

from __future__ import annotations

import logging
import re
from datetime import UTC, date, datetime
from html import unescape

import httpx

from app.fetchers.base import FetchError, get_json
from app.models import RawPosting, WorkMode

log = logging.getLogger(__name__)

UNSTOP_LIST_URL = "https://unstop.com/api/public/opportunity/search-result"
UNSTOP_PER_PAGE = 200
UNSTOP_MAX_PAGES = 10  # Keep interactive runs fast (up to 2,000 postings per feed)
UNSTOP_FEEDS = ("internships", "jobs")

_WORK_MODES = {
    "wfh": WorkMode.remote,
    "in_office": WorkMode.onsite,
    "hybrid": WorkMode.hybrid,
}
_EMP_TYPES = {
    "full_time": "full_time",
    "part_time": "part_time",
    "contractual": "contract",
}
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "unknown"


def _strip_html(raw: str | None) -> str:
    if not raw:
        return ""
    text = unescape(_TAG_RE.sub(" ", raw))
    return _WS_RE.sub(" ", text).strip()


def _parse_unstop_date(value: str | None) -> date | None:
    if not value:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S GMT%z", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(value[:28].strip(), fmt)
            return dt.astimezone(UTC).date() if dt.tzinfo else dt.date()
        except ValueError:
            continue
    if len(value) >= 10:
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None
    return None


def _parse_location_list(items: object) -> list[str]:
    if not isinstance(items, list):
        return []
    places: list[str] = []
    seen: set[str] = set()
    for loc in items:
        if not isinstance(loc, dict):
            continue
        parts = [str(loc.get(k) or "").strip() for k in ("city", "state", "country")]
        label = ", ".join(p for p in parts if p)
        if label and label.lower() not in seen:
            seen.add(label.lower())
            places.append(label)
    return places


def _parse_salary(detail: dict | None) -> tuple[int | None, int | None, str | None, str | None]:
    if not isinstance(detail, dict):
        return None, None, None, None
    pay_in = str(detail.get("pay_in") or "").lower()
    period = {"annually": "year", "monthly": "month"}.get(pay_in)
    if (
        detail.get("show_salary") != 1
        or detail.get("not_disclosed")
        or str(detail.get("currency") or "") != "fa-rupee"
        or not period
    ):
        return None, None, None, None
    lo = detail.get("min_salary")
    hi = detail.get("max_salary")
    lo_int = int(lo) if isinstance(lo, int | float) and lo > 0 else None
    hi_int = int(hi) if isinstance(hi, int | float) and hi > 0 else None
    if lo_int is None and hi_int is None:
        return None, None, None, None
    return lo_int, hi_int, "INR", period


def _posting_to_raw(item: dict, feed: str) -> RawPosting | None:
    ext_id = item.get("id")
    title = _WS_RE.sub(" ", str(item.get("title") or "")).strip()
    org = item.get("organisation") if isinstance(item.get("organisation"), dict) else {}
    company_name = _WS_RE.sub(" ", str(org.get("name") or "")).strip()
    seo_url = str(item.get("seo_url") or "").strip()
    status = str(item.get("status") or "")
    regn_open = item.get("regn_open")
    visibility = str(item.get("visibility") or "")
    description = _strip_html(str(item.get("details") or ""))

    if not ext_id or not title or not company_name or not seo_url:
        return None
    if status and status != "LIVE":
        return None
    if regn_open == 0:
        return None
    if visibility and visibility not in ("public", "both"):
        return None

    url = seo_url if seo_url.startswith("http") else f"https://unstop.com/{seo_url.lstrip('/')}"
    detail = item.get("jobDetail") if isinstance(item.get("jobDetail"), dict) else None
    work_mode = _WORK_MODES.get(str((detail or {}).get("type") or ""), WorkMode.unknown)
    emp_type = _EMP_TYPES.get(str((detail or {}).get("timing") or ""))
    if str(item.get("subtype") or "") == "internships" or feed == "internships":
        emp_type = "internship"

    sal_min, sal_max, sal_curr, sal_period = _parse_salary(detail)
    locations = _parse_location_list(item.get("locations"))
    if not locations and work_mode == WorkMode.remote:
        locations = ["Remote, India"]

    deadline = _parse_unstop_date(str(item.get("end_date") or ""))
    posted = _parse_unstop_date(str(item.get("approved_date") or ""))

    return RawPosting(
        company_slug=_slugify(company_name),
        company_name=company_name,
        source="unstop",
        external_id=str(ext_id),
        title=title,
        locations=locations or ["India"],
        is_remote=work_mode == WorkMode.remote,
        work_mode=work_mode,
        employment_type=emp_type,
        url=url,
        date_posted=posted,
        application_deadline=deadline,
        description=description or None,
        salary_min=sal_min,
        salary_max=sal_max,
        salary_currency=sal_curr,
        salary_period=sal_period,
    )


async def fetch_unstop(
    client: httpx.AsyncClient,
    *,
    feeds: tuple[str, ...] = UNSTOP_FEEDS,
    max_pages: int = 3,
    per_page: int = 100,
) -> list[RawPosting]:
    """Fetch open Indian internships & jobs from Unstop's public API."""
    results: list[RawPosting] = []
    seen_ids: set[str] = set()

    for feed in feeds:
        for page in range(1, min(max_pages, UNSTOP_MAX_PAGES) + 1):
            url = (
                f"{UNSTOP_LIST_URL}?opportunity={feed}&oppstatus=open"
                f"&per_page={per_page}&page={page}"
            )
            payload = await get_json(client, url)
            if not isinstance(payload, dict) or not isinstance(payload.get("data"), dict):
                raise FetchError(f"unstop: unexpected payload shape for {feed} page {page}")
            data_block = payload["data"]
            rows = data_block.get("data") or []
            if not isinstance(rows, list):
                break
            for row in rows:
                if not isinstance(row, dict):
                    continue
                raw = _posting_to_raw(row, feed)
                if raw is None or raw.external_id in seen_ids:
                    continue
                seen_ids.add(raw.external_id)
                results.append(raw)
            last_page = int(data_block.get("last_page") or 1)
            if page >= last_page or not rows:
                break

    log.info("unstop: fetched %d open postings across feeds=%s", len(results), feeds)
    return results
