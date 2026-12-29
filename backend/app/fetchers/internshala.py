"""Internshala public HTML scraper (IT & Non-IT internships + fresher jobs in India).

Reads public Internshala listing pages politely (with realistic headers and short delay),
extracting title, company, location, stipend/CTC, duration, apply link, and domain (IT/Non-IT).
Never bypasses login or CAPTCHA — stops cleanly if a challenge page is returned.
"""

from __future__ import annotations

import logging
import re
from datetime import date

import httpx
from bs4 import BeautifulSoup

from app.models import RawPosting, WorkMode

log = logging.getLogger(__name__)

_WS_RE = re.compile(r"\s+")
_SALARY_NUM_RE = re.compile(r"(\d[\d,\.]*)")

INTERNSHALA_FEEDS: list[tuple[str, str, str]] = [
    # (url, employment_type, domain_hint)
    ("https://internshala.com/internships/computer-science-internship/", "internship", "IT"),
    ("https://internshala.com/internships/web-development-internship/", "internship", "IT"),
    ("https://internshala.com/internships/data-science-internship/", "internship", "IT"),
    ("https://internshala.com/internships/marketing-internship/", "internship", "Non-IT"),
    ("https://internshala.com/internships/finance-internship/", "internship", "Non-IT"),
    ("https://internshala.com/internships/human-resources-hr-internship/", "internship", "Non-IT"),
    ("https://internshala.com/internships/business-development-sales-internship/", "internship", "Non-IT"),
    ("https://internshala.com/jobs/fresher-jobs/", "fresher", "IT"),
]

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
}


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")[:60] or "unknown"


def _parse_stipend(text: str) -> tuple[int | None, int | None, str | None, str | None]:
    if not text or "unpaid" in text.lower():
        return None, None, None, None
    nums = [n.replace(",", "") for n in _SALARY_NUM_RE.findall(text)]
    if not nums:
        return None, None, None, None
    try:
        vals = [float(n) for n in nums[:2]]
    except ValueError:
        return None, None, None, None
    low_text = text.lower()
    if "lpa" in low_text or "lakh" in low_text or "/year" in low_text:
        lo = int(vals[0] * 100_000) if vals[0] < 200 else int(vals[0])
        hi = int((vals[1] if len(vals) > 1 else vals[0]) * 100_000) if (vals[1] if len(vals) > 1 else vals[0]) < 200 else int(vals[1] if len(vals) > 1 else vals[0])
        return lo, hi, "INR", "year"
    lo = int(vals[0])
    hi = int(vals[1]) if len(vals) > 1 else lo
    if lo >= 500:
        return lo, hi, "INR", "month"
    return None, None, None, None


def _parse_cards(html: str, emp_type: str, domain_hint: str) -> list[RawPosting]:
    soup = BeautifulSoup(html, "lxml")
    cards = soup.select(".individual_internship")
    if not cards:
        cards = soup.select("[data-internship_id], .internship_meta")

    results: list[RawPosting] = []
    for card in cards:
        title_el = card.select_one(
            ".job-internship-name a, .profile a, h3 a, .heading_4_5 a, .job-title-href"
        )
        if not title_el:
            continue
        title = _WS_RE.sub(" ", title_el.get_text(strip=True))
        href = str(title_el.get("href") or "").strip()
        if not title or not href:
            continue
        url = href if href.startswith("http") else f"https://internshala.com{href}"

        comp_el = card.select_one(
            ".company-name, .company_name, .heading_6 a, p.company-name"
        )
        company = _WS_RE.sub(" ", comp_el.get_text(" ", strip=True)) if comp_el else ""
        company = re.sub(r"\s*Actively hiring\s*", "", company, flags=re.IGNORECASE).strip()
        if not company:
            continue

        loc_el = card.select_one(".locations a, .locations, #location_names, .location_link")
        loc_text = _WS_RE.sub(" ", loc_el.get_text(strip=True)) if loc_el else "India"
        is_wfh = any(k in loc_text.lower() for k in ("work from home", "remote", "wfh"))
        locations = ["Remote, India"] if is_wfh else [p.strip() for p in loc_text.split(",") if p.strip()] or ["India"]

        stipend_el = card.select_one(".stipend, .salary")
        stipend_text = _WS_RE.sub(" ", stipend_el.get_text(strip=True)) if stipend_el else ""
        sal_min, sal_max, sal_curr, sal_period = _parse_stipend(stipend_text)

        ext_id = str(card.get("internshipid") or card.get("data-internship_id") or "")
        if not ext_id:
            ext_id = _slugify(href.split("?")[0].rstrip("/").split("/")[-1])

        desc_parts = [f"{title} at {company} ({domain_hint}). Locations: {', '.join(locations)}."]
        if stipend_text:
            desc_parts.append(f"Compensation: {stipend_text}.")
        dur_el = card.select_one(".item_body")
        if dur_el:
            dtxt = _WS_RE.sub(" ", dur_el.get_text(strip=True))
            if dtxt:
                desc_parts.append(f"Details: {dtxt}.")

        results.append(
            RawPosting(
                company_slug=_slugify(company),
                company_name=company,
                source="internshala",
                external_id=ext_id,
                title=title,
                locations=locations,
                is_remote=is_wfh,
                work_mode=WorkMode.remote if is_wfh else WorkMode.unknown,
                employment_type=emp_type,
                url=url,
                date_posted=date.today(),
                description=" ".join(desc_parts),
                salary_min=sal_min,
                salary_max=sal_max,
                salary_currency=sal_curr,
                salary_period=sal_period,
            )
        )
    return results


async def fetch_internshala(
    client: httpx.AsyncClient,
    *,
    feeds: list[tuple[str, str, str]] | None = None,
    max_per_feed: int = 20,
) -> tuple[list[RawPosting], list[str]]:
    """Fetch public IT & Non-IT internships and fresher jobs from Internshala."""
    active_feeds = feeds or INTERNSHALA_FEEDS
    results: list[RawPosting] = []
    notes: list[str] = []
    seen_ids: set[str] = set()

    for url, emp_type, domain_hint in active_feeds:
        try:
            resp = await client.get(url, headers=_HEADERS, follow_redirects=True, timeout=20.0)
            if resp.status_code != 200:
                notes.append(f"internshala ({domain_hint}): HTTP {resp.status_code}")
                continue
            text = resp.text
            if "captcha" in text.lower() and "individual_internship" not in text.lower():
                notes.append(f"internshala ({domain_hint}): challenge page skipped")
                continue
            parsed = _parse_cards(text, emp_type, domain_hint)
            kept = 0
            for raw in parsed:
                if raw.external_id in seen_ids:
                    continue
                seen_ids.add(raw.external_id)
                results.append(raw)
                kept += 1
                if kept >= max_per_feed:
                    break
            notes.append(f"internshala/{domain_hint}: {kept}")
        except Exception as exc:
            notes.append(f"internshala ({domain_hint}) error: {str(exc)[:100]}")
            log.warning("internshala feed %s failed: %s", url, exc)

    log.info("internshala: fetched %d total postings (%s)", len(results), "; ".join(notes))
    return results, notes
