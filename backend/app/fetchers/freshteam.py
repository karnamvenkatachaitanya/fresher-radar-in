"""Clean-room Freshteam public careers page adapter."""

from __future__ import annotations

import re
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from app.fetchers.base import get_text, has_remote, register
from app.models import AtsType, Company, RawPosting, WorkMode

_WS_RE = re.compile(r"\s+")


@register(AtsType.freshteam)
async def fetch_freshteam(company: Company, client: httpx.AsyncClient) -> list[RawPosting]:
    host = company.ats_config["host"]
    base_url = f"https://{host}/jobs"
    html = await get_text(client, base_url)
    soup = BeautifulSoup(html, "lxml")

    out: list[RawPosting] = []
    seen: set[str] = set()
    for a in soup.select('a[href*="/jobs/"]'):
        href = str(a.get("href") or "").strip()
        if not href or href.rstrip("/").endswith("/jobs"):
            continue
        full_url = urljoin(base_url, href)
        job_id = full_url.split("?")[0].rstrip("/").split("/")[-1]
        if not job_id or job_id in seen or job_id == "jobs":
            continue
        seen.add(job_id)
        title = _WS_RE.sub(" ", a.get_text(" ", strip=True)).strip()
        if not title or len(title) < 3:
            continue
        remote = has_remote(title)
        out.append(
            RawPosting(
                company_slug=company.slug,
                company_name=company.name,
                source="freshteam",
                external_id=job_id,
                title=title,
                locations=["India"],
                is_remote=remote,
                work_mode=WorkMode.remote if remote else WorkMode.unknown,
                url=full_url,
            )
        )
    return out
