"""Lever public Postings API adapter.

Spec: GET https://api.lever.co/v0/postings/{site}?mode=json
"""

from __future__ import annotations

import httpx

from app.fetchers.base import FetchError, get_json, has_remote, parse_epoch_ms, register, strip_html
from app.models import AtsType, Company, RawPosting, WorkMode


@register(AtsType.lever)
async def fetch_lever(company: Company, client: httpx.AsyncClient) -> list[RawPosting]:
    site = company.ats_config["site"]
    url = f"https://api.lever.co/v0/postings/{site}?mode=json"
    payload = await get_json(client, url)
    if not isinstance(payload, list):
        raise FetchError(f"lever:{site}: expected JSON list")

    out: list[RawPosting] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        jid = item.get("id")
        title = str(item.get("text") or "").strip()
        apply_url = str(item.get("hostedUrl") or "").strip()
        if not jid or not title or not apply_url:
            continue
        cats = item.get("categories") if isinstance(item.get("categories"), dict) else {}
        locs: list[str] = []
        primary_loc = str(cats.get("location") or "").strip()
        if primary_loc:
            locs.append(primary_loc)
        for extra in cats.get("allLocations") or []:
            ex = str(extra or "").strip()
            if ex and ex not in locs:
                locs.append(ex)
        wp = str(item.get("workplaceType") or "").lower()
        mode = (
            WorkMode.remote
            if wp == "remote"
            else WorkMode.hybrid
            if wp == "hybrid"
            else WorkMode.onsite
            if wp == "onsite"
            else WorkMode.unknown
        )
        remote = mode == WorkMode.remote or has_remote(primary_loc, title)
        desc = strip_html(str(item.get("descriptionPlain") or item.get("description") or ""))
        out.append(
            RawPosting(
                company_slug=company.slug,
                company_name=company.name,
                source="lever",
                external_id=str(jid),
                title=title,
                locations=locs,
                is_remote=remote,
                work_mode=mode if mode != WorkMode.unknown else (WorkMode.remote if remote else WorkMode.unknown),
                url=apply_url,
                date_posted=parse_epoch_ms(item.get("createdAt")),
                department=str(cats.get("team") or cats.get("department") or "").strip() or None,
                description=desc[:7000] or None,
            )
        )
    return out
