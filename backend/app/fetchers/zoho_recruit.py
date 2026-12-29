"""Clean-room Zoho Recruit public careers page adapter."""

from __future__ import annotations

import re
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from app.fetchers.base import get_text, has_remote, register
from app.models import AtsType, Company, RawPosting, WorkMode

_WS_RE = re.compile(r"\s+")


@register(AtsType.zoho_recruit)
async def fetch_zoho_recruit(company: Company, client: httpx.AsyncClient) -> list[RawPosting]:
    host = company.ats_config["host"]
    base_url = f"https://{host}/jobs/Careers"
    html = await get_text(client, base_url)
    soup = BeautifulSoup(html, "lxml")

    out: list[RawPosting] = []
    seen: set[str] = set()
    for a in soup.select('a[href*="/jobs/Careers/"]'):
        href = str(a.get("href") or "").strip()
        if not href:
            continue
        full_url = urljoin(base_url, href)
        parts = [p for p in full_url.split("?")[0].split("/") if p]
        job_id = parts[-1] if parts and parts[-1].isdigit() else ""
        if not job_id or job_id in seen:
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
                source="zoho_recruit",
                external_id=job_id,
                title=title,
                locations=["India"],
                is_remote=remote,
                work_mode=WorkMode.remote if remote else WorkMode.unknown,
                url=full_url,
            )
        )
    return out
