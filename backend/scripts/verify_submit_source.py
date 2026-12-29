"""Automated Career Page Verification Agent for GitHub Issues.

Triggered by `.github/workflows/verify-career-page.yml` when a user submits a
career page URL via a GitHub Issue labeled `career-page-submission`.

Behavior:
1. Parses Company Name, URL, Domain (IT / Non-IT), and Sector from the issue body.
2. Checks duplicates against `data/companies.yaml` and `data/community_sources.yaml`.
3. Runs `verify_career_page()` (SSRF guard, blocked hosts, ATS probe, HTML/JSON-LD signals).
4. If valid career page:
   - Appends to `data/community_sources.yaml`
   - Writes structured result JSON to `GITHUB_OUTPUT` / stdout (`accepted=true`)
5. If NOT a career page, unreachable, or duplicate:
   - Skips adding to the database
   - Writes rejection reason (`accepted=false`) so the workflow comments & closes the issue.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse

import httpx
import yaml

from app.fetchers.generic_career import verify_career_page

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
COMPANIES_YAML = DATA_DIR / "companies.yaml"
COMMUNITY_YAML = DATA_DIR / "community_sources.yaml"


def _parse_issue_fields(title: str, body: str) -> dict[str, str]:
    text = f"{title or ''}\n{body or ''}"

    def grab(pattern: str) -> str:
        m = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
        return m.group(1).strip() if m else ""

    name = grab(r"(?:^|\n)[\s\-*#]*Company(?:\s*Name)?\s*[:\-]\s*(.+)")
    url = grab(r"(?:^|\n)[\s\-*#]*(?:Career(?:\s*Page)?\s*)?URL\s*[:\-]\s*(https?://\S+)")
    if not url:
        m_any = re.search(r"https?://[^\s\)\]>\"']+", body or "")
        url = m_any.group(0).strip() if m_any else ""
    url = url.rstrip(".,;)")

    domain_raw = grab(r"(?:^|\n)[\s\-*#]*Domain\s*[:\-]\s*(IT|Non[- ]?IT)")
    domain = "Non-IT" if re.match(r"non[- ]?it", domain_raw, re.I) else "IT"

    tag = grab(r"(?:^|\n)[\s\-*#]*(?:Sector|Tag)\s*[:\-]\s*(.+)") or "Community"

    if not name and url:
        host = (urlparse(url).hostname or "").lower().removeprefix("www.")
        name = host.split(".")[0].replace("-", " ").title() or "Community Company"

    return {
        "name": name[:80],
        "url": url[:400],
        "domain": domain,
        "tag": tag[:40],
    }


def _normalize_url_key(url: str) -> str:
    p = urlparse((url or "").strip().lower())
    host = (p.hostname or "").removeprefix("www.")
    path = p.path.rstrip("/")
    return f"{host}{path}"


def _is_duplicate(url: str) -> tuple[bool, str]:
    target = _normalize_url_key(url)
    if COMPANIES_YAML.exists():
        raw = yaml.safe_load(COMPANIES_YAML.read_text(encoding="utf-8")) or {}
        for c in raw.get("companies") or []:
            if not isinstance(c, dict):
                continue
            cu = str(c.get("careers_url") or "")
            if cu and _normalize_url_key(cu) == target:
                return True, f"Already present in core company registry ({c.get('name', 'company')})."

    if COMMUNITY_YAML.exists():
        raw = yaml.safe_load(COMMUNITY_YAML.read_text(encoding="utf-8")) or {}
        for s in raw.get("sources") or []:
            if not isinstance(s, dict):
                continue
            su = str(s.get("url") or "")
            if su and _normalize_url_key(su) == target:
                return True, f"Already present in community sources ({s.get('name', 'source')})."
    return False, ""


def _append_community_source(entry: dict[str, object]) -> None:
    raw = {}
    if COMMUNITY_YAML.exists():
        raw = yaml.safe_load(COMMUNITY_YAML.read_text(encoding="utf-8")) or {}
    sources = list(raw.get("sources") or [])
    sources.append(entry)
    header = (
        "# Verified community-submitted career pages.\n"
        "# Managed automatically by .github/workflows/verify-career-page.yml\n"
        "# Each entry is verified by backend/app/fetchers/generic_career.py:verify_career_page()\n"
        "# before being added and scraped every 12 hours (11:00 AM & 11:00 PM IST).\n"
    )
    COMMUNITY_YAML.write_text(header + yaml.safe_dump({"sources": sources}, sort_keys=False), encoding="utf-8")


def _write_outputs(accepted: bool, comment: str, label: str, name: str = "") -> None:
    print(json.dumps({"accepted": accepted, "label": label, "comment": comment, "name": name}, indent=2))
    out_path = os.environ.get("GITHUB_OUTPUT")
    if out_path:
        with open(out_path, "a", encoding="utf-8") as fh:
            fh.write(f"accepted={'true' if accepted else 'false'}\n")
            fh.write(f"label={label}\n")
            fh.write(f"company_name={name}\n")
            fh.write("comment<<EOF_COMMENT\n")
            fh.write(comment.strip() + "\n")
            fh.write("EOF_COMMENT\n")


async def run() -> None:
    title = os.environ.get("ISSUE_TITLE", "")
    body = os.environ.get("ISSUE_BODY", "")
    fields = _parse_issue_fields(title, body)
    name, url, domain, tag = fields["name"], fields["url"], fields["domain"], fields["tag"]

    if not url:
        _write_outputs(
            False,
            "❌ **Skipped:** No valid `http://` or `https://` career page URL was found in this submission.",
            "rejected",
        )
        return

    dup, dup_reason = _is_duplicate(url)
    if dup:
        _write_outputs(
            False,
            f"⏭️ **Skipped (Duplicate):** {dup_reason}\n\nURL: `{url}`",
            "duplicate",
            name,
        )
        return

    async with httpx.AsyncClient(follow_redirects=True, timeout=22.0) as client:
        verdict = await verify_career_page(client, name=name, url=url, ats_hint="auto")

    if not verdict["is_career_page"]:
        _write_outputs(
            False,
            (
                f"❌ **Skipped — Not Verified as a Career Page**\n\n"
                f"- **Submitted URL:** `{url}`\n"
                f"- **Reason:** {verdict['reason']}\n\n"
                "Please submit the company's direct official careers page or ATS board (Greenhouse, Lever, Ashby, Workday, Keka, Zoho Recruit, Freshteam, SmartRecruiters, or Workable)."
            ),
            "rejected",
            name,
        )
        return

    entry = {
        "name": name,
        "url": url,
        "domain": domain,
        "tag": tag,
        "detected_ats": str(verdict["detected_ats"]),
        "verified_at": datetime.now(UTC).strftime("%Y-%m-%d"),
    }
    _append_community_source(entry)

    _write_outputs(
        True,
        (
            f"✅ **Verified & Added to FresherRadar IN!**\n\n"
            f"- **Company:** {name}\n"
            f"- **URL:** `{url}`\n"
            f"- **Domain:** {domain} · **Sector:** {tag}\n"
            f"- **Detection:** {verdict['reason']}\n\n"
            "This career page has been added to our shared database (`backend/data/community_sources.yaml`) "
            "and will be automatically scraped & deployed in the upcoming **Scrape & Deploy GitHub Pages** run "
            "(and every 12 hours at **11:00 AM & 11:00 PM IST**)."
        ),
        "verified-added",
        name,
    )


if __name__ == "__main__":
    asyncio.run(run())
