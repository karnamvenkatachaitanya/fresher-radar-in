"""Workday public CXS jobs endpoint adapter.

Spec: POST https://{host}/wday/cxs/{tenant}/{site}/jobs
"""

from __future__ import annotations

import httpx

from app.fetchers.base import FetchError, has_remote, post_json, register
from app.models import AtsType, Company, RawPosting, WorkMode


@register(AtsType.workday)
async def fetch_workday(company: Company, client: httpx.AsyncClient) -> list[RawPosting]:
    host = company.ats_config["host"]
    tenant = company.ats_config["tenant"]
    site = company.ats_config["site"]
    endpoint = f"https://{host}/wday/cxs/{tenant}/{site}/jobs"

    out: list[RawPosting] = []
    limit = 20
    for term in ("intern", "fresher", "graduate"):
        for page in range(3):
            body = {"appliedFacets": {}, "limit": limit, "offset": page * limit, "searchText": term}
            payload = await post_json(client, endpoint, json=body, headers={"Accept": "application/json"})
            if not isinstance(payload, dict):
                raise FetchError(f"workday:{company.slug}: invalid response")
            postings = payload.get("jobPostings") or []
            if not isinstance(postings, list) or not postings:
                break
            for item in postings:
                if not isinstance(item, dict):
                    continue
                title = str(item.get("title") or "").strip()
                ext_path = str(item.get("externalPath") or "").strip()
                if not title or not ext_path:
                    continue
                ext_id = ext_path.rstrip("/").split("/")[-1][:80]
                loc = str(item.get("locationsText") or "").strip()
                remote = has_remote(loc, title)
                out.append(
                    RawPosting(
                        company_slug=company.slug,
                        company_name=company.name,
                        source="workday",
                        external_id=ext_id,
                        title=title,
                        locations=[loc] if loc else [],
                        is_remote=remote,
                        work_mode=WorkMode.remote if remote else WorkMode.unknown,
                        url=f"https://{host}/{site}{ext_path}",
                    )
                )
            if len(postings) < limit:
                break

    deduped = {p.external_id: p for p in out}
    return list(deduped.values())
