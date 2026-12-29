"""Ashby public Job Board API adapter.

Spec: GET https://api.ashbyhq.com/posting-api/job-board/{site}?includeCompensation=true
"""

from __future__ import annotations

import httpx

from app.fetchers.base import FetchError, get_json, has_remote, parse_iso_date, register, strip_html
from app.models import AtsType, Company, RawPosting, WorkMode


@register(AtsType.ashby)
async def fetch_ashby(company: Company, client: httpx.AsyncClient) -> list[RawPosting]:
    site = company.ats_config["site"]
    url = f"https://api.ashbyhq.com/posting-api/job-board/{site}?includeCompensation=true"
    payload = await get_json(client, url)
    if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
        raise FetchError(f"ashby:{site}: unexpected payload")

    out: list[RawPosting] = []
    for item in payload["jobs"]:
        if not isinstance(item, dict) or item.get("isListed") is False:
            continue
        jid = item.get("id")
        title = str(item.get("title") or "").strip()
        apply_url = str(item.get("jobUrl") or item.get("applyUrl") or "").strip()
        if not jid or not title or not apply_url:
            continue
        locs = [str(item["location"]).strip()] if item.get("location") else []
        for sec in item.get("secondaryLocations") or []:
            if isinstance(sec, dict) and sec.get("location"):
                locs.append(str(sec["location"]).strip())
        remote = bool(item.get("isRemote")) or has_remote(*locs, title)
        wp = str(item.get("workplaceType") or "").lower()
        mode = WorkMode.remote if (remote or wp == "remote") else WorkMode.hybrid if wp == "hybrid" else WorkMode.unknown
        out.append(
            RawPosting(
                company_slug=company.slug,
                company_name=company.name,
                source="ashby",
                external_id=str(jid),
                title=title,
                locations=locs,
                is_remote=remote,
                work_mode=mode,
                url=apply_url,
                date_posted=parse_iso_date(item.get("publishedAt")),
                department=str(item.get("department") or item.get("team") or "").strip() or None,
                description=strip_html(str(item.get("descriptionPlain") or item.get("descriptionHtml") or ""))[:7000] or None,
            )
        )
    return out
