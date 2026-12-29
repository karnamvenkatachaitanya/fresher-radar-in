"""Workable public Widget API adapter.

Spec: GET https://apply.workable.com/api/v1/widget/accounts/{account}
"""

from __future__ import annotations

import httpx

from app.fetchers.base import FetchError, get_json, has_remote, parse_iso_date, register
from app.models import AtsType, Company, RawPosting, WorkMode


@register(AtsType.workable)
async def fetch_workable(company: Company, client: httpx.AsyncClient) -> list[RawPosting]:
    account = company.ats_config["account"]
    url = f"https://apply.workable.com/api/v1/widget/accounts/{account}"
    payload = await get_json(client, url)
    if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
        raise FetchError(f"workable:{account}: unexpected payload")

    out: list[RawPosting] = []
    for item in payload["jobs"]:
        if not isinstance(item, dict):
            continue
        code = item.get("shortcode")
        title = str(item.get("title") or "").strip()
        if not code or not title:
            continue
        loc_parts = [item.get("city"), item.get("state"), item.get("country")]
        loc_str = ", ".join(str(p).strip() for p in loc_parts if p)
        remote = bool(item.get("telecommuting")) or has_remote(loc_str, title)
        apply_url = str(item.get("url") or f"https://apply.workable.com/{account}/j/{code}/").strip()
        out.append(
            RawPosting(
                company_slug=company.slug,
                company_name=company.name,
                source="workable",
                external_id=str(code),
                title=title,
                locations=[loc_str] if loc_str else [],
                is_remote=remote,
                work_mode=WorkMode.remote if remote else WorkMode.unknown,
                url=apply_url,
                date_posted=parse_iso_date(item.get("published_on")),
                department=str(item.get("department") or "").strip() or None,
            )
        )
    return out
