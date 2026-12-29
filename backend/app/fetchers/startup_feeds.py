"""Startup & Indian tech board adapters inspired by freehire (MIT).

- Instahyre public JSON search (`/api/v1/candidate_opportunities/job_search`, skipping `is_sourced` copies)
- Remotive public remote jobs API (`https://remotive.com/api/remote-jobs`)
- RemoteOK public JSON API (`https://remoteok.com/api`)
- Arbeitnow public API (`https://www.arbeitnow.com/api/job-board-api`)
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

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")[:60] or "unknown"


def _strip_html(raw: str | None) -> str:
    if not raw:
        return ""
    return _WS_RE.sub(" ", unescape(_TAG_RE.sub(" ", raw))).strip()


def _parse_iso_date(val: str | None) -> date | None:
    if not val:
        return None
    try:
        dt = datetime.fromisoformat(val.replace("Z", "+00:00"))
        return dt.astimezone(UTC).date()
    except ValueError:
        if len(val) >= 10:
            try:
                return date.fromisoformat(val[:10])
            except ValueError:
                return None
    return None


async def fetch_instahyre(
    client: httpx.AsyncClient,
    *,
    company_sizes: tuple[str, ...] = ("1", "3"),
    max_pages_per_bucket: int = 1,
) -> list[RawPosting]:
    """Fetch Indian startup/tech listings from Instahyre's public JSON search API.

    Honors freehire's verified findings:
    - Live endpoint: /api/v1/candidate_opportunities/job_search
    - Filters out `is_sourced=true` copies of careers-site postings
    - Politely caps page count so residential IPs stay well below rate limits
    """
    results: list[RawPosting] = []
    seen: set[str] = set()
    base_url = "https://www.instahyre.com/api/v1/candidate_opportunities/job_search"

    for size_bucket in company_sizes:
        for page in range(max_pages_per_bucket):
            offset = page * 35
            url = f"{base_url}?company_size={size_bucket}&limit=35&offset={offset}"
            try:
                payload = await get_json(client, url)
            except Exception as exc:
                log.warning("instahyre bucket %s offset %d failed: %s", size_bucket, offset, exc)
                break
            if not isinstance(payload, dict):
                break
            objects = payload.get("objects") or []
            if not isinstance(objects, list) or not objects:
                break
            for obj in objects:
                if not isinstance(obj, dict):
                    continue
                if obj.get("is_sourced"):
                    continue  # drop copies of employer ATS pages
                oid = obj.get("id")
                title = _WS_RE.sub(" ", str(obj.get("title") or "")).strip()
                emp = obj.get("employer") if isinstance(obj.get("employer"), dict) else {}
                company = _WS_RE.sub(" ", str(emp.get("company_name") or obj.get("company_name") or "")).strip()
                if not oid or not title or not company:
                    continue
                ext_id = str(oid)
                if ext_id in seen:
                    continue
                seen.add(ext_id)
                rel_url = str(obj.get("public_url") or obj.get("candidate_url") or f"/job-{oid}/")
                full_url = rel_url if rel_url.startswith("http") else f"https://www.instahyre.com{rel_url}"
                locs_raw = str(obj.get("locations") or "").strip()
                locs = [p.strip() for p in locs_raw.split(",") if p.strip()] or ["India"]
                is_wfh = any("work from home" in l.lower() or "remote" in l.lower() for l in locs)
                skills = obj.get("keywords") or []
                desc_bits = [f"{title} at {company}. Locations: {', '.join(locs)}."]
                if isinstance(skills, list) and skills:
                    desc_bits.append("Skills: " + ", ".join(str(s) for s in skills[:15]))
                exp_min = obj.get("experience_min")
                exp_max = obj.get("experience_max")
                if isinstance(exp_min, int) or isinstance(exp_max, int):
                    desc_bits.append(f"Experience: {exp_min or 0}-{exp_max or '?'} years.")
                results.append(
                    RawPosting(
                        company_slug=_slugify(company),
                        company_name=company,
                        source="instahyre",
                        external_id=ext_id,
                        title=title,
                        locations=locs,
                        is_remote=is_wfh,
                        work_mode=WorkMode.remote if is_wfh else WorkMode.unknown,
                        url=full_url,
                        description=" ".join(desc_bits),
                    )
                )
    log.info("instahyre: fetched %d direct startup/tech postings", len(results))
    return results


async def fetch_remotive(client: httpx.AsyncClient, *, limit: int = 120) -> list[RawPosting]:
    """Fetch remote-friendly startup roles from Remotive's public API (keeping India / Worldwide)."""
    results: list[RawPosting] = []
    for cat in ("software-dev", "data", "devops", "qa", "design"):
        url = f"https://remotive.com/api/remote-jobs?category={cat}&limit={limit}"
        try:
            payload = await get_json(client, url)
        except Exception as exc:
            log.warning("remotive %s failed: %s", cat, exc)
            continue
        if not isinstance(payload, dict):
            continue
        for item in (payload.get("jobs") or []):
            if not isinstance(item, dict):
                continue
            loc = str(item.get("candidate_required_location") or "Worldwide").strip()
            low_loc = loc.lower()
            if not any(k in low_loc for k in ("worldwide", "anywhere", "india", "apac", "asia", "global", "")):
                continue
            if low_loc and not any(k in low_loc for k in ("worldwide", "anywhere", "india", "apac", "asia", "global")):
                continue
            jid = item.get("id")
            title = str(item.get("title") or "").strip()
            company = str(item.get("company_name") or "").strip()
            jurl = str(item.get("url") or "").strip()
            if not jid or not title or not company or not jurl:
                continue
            tags = item.get("tags") or []
            desc = _strip_html(str(item.get("description") or ""))
            if tags:
                desc = f"{desc} Skills: {', '.join(str(t) for t in tags[:15])}"
            results.append(
                RawPosting(
                    company_slug=_slugify(company),
                    company_name=company,
                    source="remotive",
                    external_id=str(jid),
                    title=title,
                    locations=[f"Remote ({loc})"],
                    is_remote=True,
                    work_mode=WorkMode.remote,
                    employment_type="internship" if "intern" in str(item.get("job_type") or "").lower() else None,
                    url=jurl,
                    date_posted=_parse_iso_date(str(item.get("publication_date") or "")),
                    description=desc[:6000] or None,
                )
            )
    log.info("remotive: fetched %d India/Worldwide remote roles", len(results))
    return results


async def fetch_remoteok(client: httpx.AsyncClient) -> list[RawPosting]:
    """Fetch remote startup roles from RemoteOK's public API."""
    url = "https://remoteok.com/api"
    try:
        payload = await get_json(client, url)
    except Exception as exc:
        raise FetchError(f"remoteok failed: {exc}") from exc
    if not isinstance(payload, list):
        raise FetchError("remoteok returned unexpected JSON shape")

    results: list[RawPosting] = []
    for item in payload:
        if not isinstance(item, dict) or not item.get("id") or not item.get("position"):
            continue
        loc = str(item.get("location") or "Worldwide").strip()
        low_loc = loc.lower()
        if loc and not any(k in low_loc for k in ("worldwide", "anywhere", "india", "apac", "asia", "remote", "global")):
            continue
        company = str(item.get("company") or "").strip()
        title = str(item.get("position") or "").strip()
        jurl = str(item.get("url") or "").strip()
        if not company or not title or not jurl:
            continue
        tags = item.get("tags") or []
        desc = _strip_html(str(item.get("description") or ""))
        if tags:
            desc = f"{desc} Skills: {', '.join(str(t) for t in tags[:15])}"
        results.append(
            RawPosting(
                company_slug=_slugify(company),
                company_name=company,
                source="remoteok",
                external_id=str(item["id"]),
                title=title,
                locations=[f"Remote ({loc or 'Worldwide'})"],
                is_remote=True,
                work_mode=WorkMode.remote,
                url=jurl,
                date_posted=_parse_iso_date(str(item.get("date") or "")),
                description=desc[:6000] or None,
            )
        )
    log.info("remoteok: fetched %d India/Worldwide remote roles", len(results))
    return results
