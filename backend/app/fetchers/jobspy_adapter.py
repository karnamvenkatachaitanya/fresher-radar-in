"""Multi-board scraper adapter powered by open-source JobSpy (MIT: speedyapply/JobSpy).

Supports concurrent scraping across:
- LinkedIn (`linkedin`)
- Indeed India (`indeed`, country_indeed='India')
- Naukri (`naukri`)
- Glassdoor India (`glassdoor`, country_indeed='India')
- Google Jobs (`google`)

Each site runs isolated so a rate-limit or timeout on one board never breaks the others.
"""

from __future__ import annotations

import logging
import math
import re
from datetime import date
from typing import Any

from app.models import RawPosting, WorkMode

log = logging.getLogger(__name__)

JOBSPY_SITES = ("linkedin", "indeed", "naukri", "glassdoor", "google")

DEFAULT_INDIA_QUERIES = (
    "software engineer intern",
    "software engineer fresher",
    "data analyst fresher intern",
    "graduate engineer trainee",
    "marketing intern fresher",
    "hr finance business development intern",
)

_WS_RE = re.compile(r"\s+")


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return slug[:60] or "unknown"


def _clean_str(val: Any) -> str | None:
    if val is None:
        return None
    if isinstance(val, float) and math.isnan(val):
        return None
    s = str(val).strip()
    if not s or s.lower() in ("nan", "none", "nat"):
        return None
    return s


def _clean_int(val: Any) -> int | None:
    if val is None:
        return None
    try:
        f = float(val)
        if math.isnan(f) or f <= 0:
            return None
        return int(round(f))
    except (ValueError, TypeError):
        return None


def _clean_date(val: Any) -> date | None:
    if val is None:
        return None
    if isinstance(val, date):
        return val
    s = _clean_str(val)
    if not s:
        return None
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        return None


def _normalize_period(interval: str | None) -> str | None:
    if not interval:
        return None
    low = interval.lower()
    if "year" in low or "ann" in low:
        return "year"
    if "month" in low:
        return "month"
    return None


def _row_to_raw(row: dict[str, Any], default_site: str) -> RawPosting | None:
    site = (_clean_str(row.get("site")) or default_site).lower()
    if site not in JOBSPY_SITES:
        site = default_site
    title = _clean_str(row.get("title"))
    company = _clean_str(row.get("company"))
    url = _clean_str(row.get("job_url_direct")) or _clean_str(row.get("job_url"))
    if not title or not company or not url:
        return None

    ext_id = _clean_str(row.get("id")) or url.split("?")[0].rstrip("/").split("/")[-1][:64]
    loc_str = _clean_str(row.get("location"))
    locations = [loc_str] if loc_str else ["India"]
    is_remote = bool(row.get("is_remote")) if row.get("is_remote") is not None else False
    if loc_str and "remote" in loc_str.lower():
        is_remote = True

    work_mode = WorkMode.remote if is_remote else WorkMode.unknown
    job_type = _clean_str(row.get("job_type"))
    emp_type = "internship" if (job_type and "intern" in job_type.lower()) else None

    sal_min = _clean_int(row.get("min_amount"))
    sal_max = _clean_int(row.get("max_amount"))
    sal_curr = _clean_str(row.get("currency"))
    sal_period = _normalize_period(_clean_str(row.get("interval")))
    if sal_curr:
        sal_curr = sal_curr.upper()

    desc = _clean_str(row.get("description"))
    if desc:
        desc = _WS_RE.sub(" ", desc).strip()

    # Preserve Naukri/JobSpy structured experience_range & job_level even when description is empty
    exp_range = _clean_str(row.get("experience_range"))
    job_level = _clean_str(row.get("job_level"))
    meta_parts = []
    if exp_range:
        meta_parts.append(f"Experience: {exp_range}")
    if job_level:
        meta_parts.append(f"Level: {job_level}")
    if meta_parts:
        prefix = " · ".join(meta_parts)
        desc = f"{prefix}\n\n{desc}" if desc else prefix

    return RawPosting(
        company_slug=_slugify(company),
        company_name=company,
        source=site,  # type: ignore[arg-type]
        external_id=f"{site}-{_slugify(ext_id)}",
        title=title,
        locations=locations,
        is_remote=is_remote,
        work_mode=work_mode,
        employment_type=emp_type,
        url=url,
        date_posted=_clean_date(row.get("date_posted")),
        description=desc,
        salary_min=sal_min,
        salary_max=sal_max,
        salary_currency=sal_curr,
        salary_period=sal_period,
    )


def scrape_jobspy_sync(
    *,
    sites: tuple[str, ...] = ("linkedin", "indeed", "naukri"),
    queries: tuple[str, ...] = DEFAULT_INDIA_QUERIES,
    location: str = "India",
    results_wanted: int = 20,
    hours_old: int = 168,
) -> tuple[list[RawPosting], list[str]]:
    """Run JobSpy across selected sites & queries synchronously (execute via asyncio.to_thread)."""
    from jobspy import scrape_jobs  # imported lazily so app boots even if optional

    postings: list[RawPosting] = []
    notes: list[str] = []
    seen_keys: set[str] = set()

    for site in sites:
        if site not in JOBSPY_SITES:
            continue
        site_count = 0
        for q in queries:
            try:
                kwargs: dict[str, Any] = {
                    "site_name": [site],
                    "search_term": q,
                    "location": location,
                    "results_wanted": results_wanted,
                    "hours_old": hours_old,
                    "verbose": 0,
                }
                if site in ("indeed", "glassdoor"):
                    kwargs["country_indeed"] = "India"
                if site == "google":
                    kwargs["google_search_term"] = f"{q} in {location}"
                if site == "linkedin":
                    kwargs["linkedin_fetch_description"] = True

                df = scrape_jobs(**kwargs)
                if df is None or len(df) == 0:
                    continue
                for rec in df.to_dict(orient="records"):
                    raw = _row_to_raw(rec, site)
                    if raw is None:
                        continue
                    dedup_key = f"{raw.source}:{raw.company_slug}:{raw.title.lower()}"
                    if dedup_key in seen_keys:
                        continue
                    seen_keys.add(dedup_key)
                    postings.append(raw)
                    site_count += 1
            except Exception as exc:
                notes.append(f"{site} ('{q}') error: {str(exc)[:140]}")
                log.warning("jobspy %s query '%s' failed: %s", site, q, exc)
        notes.append(f"{site}: {site_count} postings")

    return postings, notes
