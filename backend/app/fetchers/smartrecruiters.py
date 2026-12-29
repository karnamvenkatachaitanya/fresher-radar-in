"""SmartRecruiters public Postings API adapter.

Spec: GET https://api.smartrecruiters.com/v1/companies/{company_id}/postings
"""

from __future__ import annotations

import httpx

from app.fetchers.base import FetchError, get_json, has_remote, parse_iso_date, register
from app.models import AtsType, Company, RawPosting, WorkMode


@register(AtsType.smartrecruiters)
async def fetch_smartrecruiters(company: Company, client: httpx.AsyncClient) -> list[RawPosting]:
    cid = company.ats_config["company_id"]
    out: list[RawPosting] = []
    offset = 0
    limit = 100
    for _ in range(10):
        url = f"https://api.smartrecruiters.com/v1/companies/{cid}/postings?limit={limit}&offset={offset}"
        payload = await get_json(client, url)
        if not isinstance(payload, dict) or not isinstance(payload.get("content"), list):
            raise FetchError(f"smartrecruiters:{cid}: unexpected payload")
        rows = payload["content"]
        for item in rows:
            if not isinstance(item, dict):
                continue
            jid = item.get("id")
            title = str(item.get("name") or "").strip()
            if not jid or not title:
                continue
            loc = item.get("location") if isinstance(item.get("location"), dict) else {}
            loc_str = ", ".join(p for p in [loc.get("city"), loc.get("region"), loc.get("country")] if p)
            remote = bool(loc.get("remote")) or has_remote(loc_str, title)
            dept = (item.get("department") or {}).get("label") if isinstance(item.get("department"), dict) else None
            out.append(
                RawPosting(
                    company_slug=company.slug,
                    company_name=company.name,
                    source="smartrecruiters",
                    external_id=str(jid),
                    title=title,
                    locations=[loc_str] if loc_str else [],
                    is_remote=remote,
                    work_mode=WorkMode.remote if remote else WorkMode.unknown,
                    url=f"https://jobs.smartrecruiters.com/{cid}/{jid}",
                    date_posted=parse_iso_date(item.get("releasedDate")),
                    department=str(dept).strip() if dept else None,
                )
            )
        total = int(payload.get("totalFound") or 0)
        offset += len(rows)
        if not rows or offset >= total:
            break
    return out
