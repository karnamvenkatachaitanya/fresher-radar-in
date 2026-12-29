"""Greenhouse public Job Board API adapter.

Spec: GET https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true
"""

from __future__ import annotations

import httpx

from app.fetchers.base import FetchError, get_json, has_remote, parse_iso_date, register, strip_html
from app.models import AtsType, Company, RawPosting, WorkMode


@register(AtsType.greenhouse)
async def fetch_greenhouse(company: Company, client: httpx.AsyncClient) -> list[RawPosting]:
    token = company.ats_config["board_token"]
    url = f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true"
    payload = await get_json(client, url)
    if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
        raise FetchError(f"greenhouse:{token}: unexpected JSON structure")

    out: list[RawPosting] = []
    for item in payload["jobs"]:
        if not isinstance(item, dict):
            continue
        jid = item.get("id")
        title = str(item.get("title") or "").strip()
        apply_url = str(item.get("absolute_url") or "").strip()
        if not jid or not title or not apply_url:
            continue
        loc_obj = item.get("location") if isinstance(item.get("location"), dict) else {}
        loc_name = str(loc_obj.get("name") or "").strip()
        locs = [loc_name] if loc_name else []
        depts = item.get("departments") or []
        dept = str(depts[0].get("name") or "").strip() if depts and isinstance(depts[0], dict) else None
        remote = has_remote(loc_name, title)
        out.append(
            RawPosting(
                company_slug=company.slug,
                company_name=company.name,
                source="greenhouse",
                external_id=str(jid),
                title=title,
                locations=locs,
                is_remote=remote,
                work_mode=WorkMode.remote if remote else WorkMode.unknown,
                url=apply_url,
                date_posted=parse_iso_date(item.get("updated_at") or item.get("first_published")),
                department=dept or None,
                description=strip_html(str(item.get("content") or ""))[:7000] or None,
            )
        )
    return out
