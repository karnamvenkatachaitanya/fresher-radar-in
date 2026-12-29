"""Smart generic career-page scraper + ATS URL auto-detector.

Allows users to add ANY company career page URL from the UI:
1. Auto-detects Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Keka, Zoho Recruit,
   or Freshteam URLs and routes to the structured official ATS API fetcher.
2. For custom HTML career pages, extracts postings from:
   - Schema.org JSON-LD `JobPosting` objects (highest quality)
   - Semantic job links (`<a>` tags with job/career/opening/role URL paths and titles)
"""

from __future__ import annotations

import ipaddress
import json
import logging
import re
import socket
from datetime import date
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app.fetchers.base import get_fetcher
from app.models import AtsType, Company, RawPosting, WorkMode

log = logging.getLogger(__name__)

_WS_RE = re.compile(r"\s+")
_JOB_HREF_RE = re.compile(
    r"/(?:job|jobs|career|careers|opening|openings|position|positions|role|roles|intern|vacancy|vacancies|apply|requisition)[s/\-_\?=]",
    re.IGNORECASE,
)
_NOISE_TITLES = re.compile(
    r"^(?:apply|apply now|learn more|read more|view all|see all|home|about|contact|login|sign in|privacy|terms|cookies|back|next|previous|careers|jobs|search|filter|submit)$",
    re.IGNORECASE,
)


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")[:60] or "custom-company"


def detect_ats_from_url(url: str) -> tuple[str, dict[str, str]]:
    """Infer ATS provider and config from a pasted careers URL."""
    parsed = urlparse(url.strip())
    host = parsed.netloc.lower()
    path_parts = [p for p in parsed.path.split("/") if p]

    if "greenhouse.io" in host and path_parts:
        token = path_parts[0]
        return "greenhouse", {"board_token": token}
    if "lever.co" in host and path_parts:
        return "lever", {"site": path_parts[0]}
    if "ashbyhq.com" in host and path_parts:
        return "ashby", {"site": path_parts[0]}
    if "smartrecruiters.com" in host and path_parts:
        return "smartrecruiters", {"company_id": path_parts[0]}
    if "workable.com" in host and path_parts:
        return "workable", {"account": path_parts[0]}
    if host.endswith(".keka.com"):
        return "keka", {"host": host}
    if "zohorecruit." in host:
        return "zoho_recruit", {"host": host}
    if host.endswith(".freshteam.com"):
        return "freshteam", {"host": host}
    return "generic_html", {}


def _extract_jsonld_jobs(soup: BeautifulSoup, page_url: str, company_name: str, company_slug: str) -> list[RawPosting]:
    results: list[RawPosting] = []
    for script in soup.find_all("script", type="application/ld+json"):
        raw_json = script.string or ""
        if not raw_json.strip():
            continue
        try:
            data = json.loads(raw_json)
        except json.JSONDecodeError:
            continue
        nodes = data if isinstance(data, list) else data.get("@graph", [data]) if isinstance(data, dict) else []
        for node in nodes:
            if not isinstance(node, dict):
                continue
            ntype = node.get("@type")
            if ntype != "JobPosting" and not (isinstance(ntype, list) and "JobPosting" in ntype):
                continue
            title = _WS_RE.sub(" ", str(node.get("title") or "")).strip()
            if not title:
                continue
            jurl = str(node.get("url") or page_url).strip()
            if not jurl.startswith("http"):
                jurl = urljoin(page_url, jurl)
            desc = BeautifulSoup(str(node.get("description") or ""), "lxml").get_text(" ", strip=True)
            loc_str = "India"
            jl = node.get("jobLocation")
            if isinstance(jl, dict):
                addr = jl.get("address") or {}
                loc_str = ", ".join(filter(None, [addr.get("addressLocality"), addr.get("addressRegion"), addr.get("addressCountry")])) or "India"
            elif isinstance(jl, list) and jl and isinstance(jl[0], dict):
                addr = jl[0].get("address") or {}
                loc_str = ", ".join(filter(None, [addr.get("addressLocality"), addr.get("addressRegion"), addr.get("addressCountry")])) or "India"
            is_remote = "TELECOMMUTE" in str(node.get("jobLocationType") or "").upper() or "remote" in loc_str.lower()
            dp_raw = str(node.get("datePosted") or "")
            dp = None
            if len(dp_raw) >= 10:
                try:
                    dp = date.fromisoformat(dp_raw[:10])
                except ValueError:
                    dp = None
            results.append(
                RawPosting(
                    company_slug=company_slug,
                    company_name=company_name,
                    source="custom",
                    external_id=f"jsonld-{_slugify(title)}-{_slugify(jurl)[-16:]}",
                    title=title,
                    locations=[loc_str],
                    is_remote=is_remote,
                    work_mode=WorkMode.remote if is_remote else WorkMode.unknown,
                    url=jurl,
                    date_posted=dp,
                    description=desc[:6000] or None,
                )
            )
    return results


def _extract_anchor_jobs(soup: BeautifulSoup, page_url: str, company_name: str, company_slug: str) -> list[RawPosting]:
    results: list[RawPosting] = []
    seen_urls: set[str] = set()
    for a in soup.find_all("a", href=True):
        href = str(a["href"]).strip()
        if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue
        full_url = urljoin(page_url, href)
        if full_url in seen_urls or not full_url.startswith("http"):
            continue
        if not _JOB_HREF_RE.search(full_url):
            continue
        text = _WS_RE.sub(" ", a.get_text(" ", strip=True)).strip()
        if len(text) < 5 or len(text) > 120 or _NOISE_TITLES.match(text):
            continue
        # Must look like a job title or contain role nouns
        low = text.lower()
        if not any(
            k in low
            for k in (
                "engineer", "developer", "intern", "analyst", "designer", "manager",
                "associate", "executive", "trainee", "specialist", "scientist", "architect",
                "coordinator", "consultant", "marketing", "finance", "hr", "sales",
                "operations", "account", "graduate", "fresher", "apprentice", "qa", "devops",
                "product", "data", "security", "cloud", "support", "writer", "recruiter",
            )
        ):
            continue
        seen_urls.add(full_url)
        results.append(
            RawPosting(
                company_slug=company_slug,
                company_name=company_name,
                source="custom",
                external_id=f"link-{_slugify(text)[:36]}-{abs(hash(full_url)) % 100000}",
                title=text,
                locations=["India"],
                is_remote="remote" in low,
                work_mode=WorkMode.remote if "remote" in low else WorkMode.unknown,
                url=full_url,
                date_posted=date.today(),
                description=f"{text} opening found directly on {company_name}'s official career page ({page_url}).",
            )
        )
        if len(results) >= 40:
            break
    return results


async def fetch_custom_career_page(
    client: httpx.AsyncClient,
    *,
    name: str,
    url: str,
    ats_hint: str = "auto",
) -> tuple[list[RawPosting], str]:
    """Scrape any user-added career page URL (auto-detecting ATS or falling back to HTML/JSON-LD)."""
    slug = _slugify(name)
    detected_ats, cfg = detect_ats_from_url(url) if ats_hint == "auto" else (ats_hint, detect_ats_from_url(url)[1])

    # Route known ATS platforms to our structured fetchers
    if detected_ats != "generic_html" and detected_ats in AtsType._value2member_map_ and cfg:
        try:
            company = Company(
                name=name,
                slug=slug,
                tier=2,
                ats=AtsType(detected_ats),
                ats_config=cfg,
                careers_url=url,
                enabled=True,
            )
            fetcher = get_fetcher(company)
            if fetcher is not None:
                postings = await fetcher(company, client)
                return postings, f"ats:{detected_ats}"
        except Exception as exc:
            log.warning("Custom ATS route %s failed for %s, falling back to generic HTML: %s", detected_ats, url, exc)

    # Generic HTML + JSON-LD JobPosting fallback
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }
    resp = await client.get(url, headers=headers, follow_redirects=True, timeout=22.0)
    if resp.status_code != 200:
        raise RuntimeError(f"HTTP {resp.status_code} from {urlparse(url).netloc}")
    soup = BeautifulSoup(resp.text, "lxml")

    jsonld = _extract_jsonld_jobs(soup, url, name, slug)
    if jsonld:
        return jsonld, "jsonld"
    anchors = _extract_anchor_jobs(soup, url, name, slug)
    return anchors, "generic_html"


_BLOCKED_HOSTS = {
    "youtube.com",
    "youtu.be",
    "instagram.com",
    "facebook.com",
    "fb.com",
    "twitter.com",
    "x.com",
    "tiktok.com",
    "reddit.com",
    "wikipedia.org",
    "pinterest.com",
    "medium.com",
    "amazon.in",
    "amazon.com",
    "flipkart.com",
    "netflix.com",
    "spotify.com",
    "whatsapp.com",
    "t.me",
    "telegram.org",
    "docs.google.com",
    "drive.google.com",
    "forms.gle",
    "bit.ly",
    "tinyurl.com",
}

_CAREER_PATH_RE = re.compile(
    r"/(?:career|careers|jobs?|openings?|vacanc(?:y|ies)|opportunities|hiring|join-us|join|work-with-us|positions?|campus|internships?|recruitment)(?:[/?#\-_]|$)",
    re.IGNORECASE,
)
_CAREER_TEXT_RE = re.compile(
    r"\b(?:open positions?|open roles?|current openings?|we(?:'re| are) hiring|join our team|career opportunities|job openings?|apply now|search jobs|view jobs|all jobs|browse jobs|internships?)\b",
    re.IGNORECASE,
)
_ATS_EMBED_RE = re.compile(
    r"(?:boards\.greenhouse\.io|jobs\.lever\.co|jobs\.ashbyhq\.com|jobs\.smartrecruiters\.com|apply\.workable\.com|myworkdayjobs\.com|\.keka\.com|zohorecruit\.|\.freshteam\.com)",
    re.IGNORECASE,
)


def is_safe_public_url(url: str) -> tuple[bool, str]:
    """Validate HTTP(S) URL and block private/loopback/reserved IPs (SSRF guard)."""
    try:
        parsed = urlparse((url or "").strip())
    except Exception:
        return False, "Invalid URL format."
    if parsed.scheme not in ("http", "https"):
        return False, "Only http:// or https:// URLs are allowed."
    host = (parsed.hostname or "").lower().strip()
    if not host or "." not in host:
        return False, "URL must have a valid public domain name."
    if host in ("localhost",) or host.endswith(".local") or host.endswith(".internal"):
        return False, "Local or internal hostnames are not allowed."

    base_host = host.removeprefix("www.")
    if base_host in _BLOCKED_HOSTS or any(base_host.endswith(f".{bh}") for bh in _BLOCKED_HOSTS):
        return False, f"{base_host} is not a company career page."

    # Guard against literal IP addresses or DNS resolving to private ranges
    try:
        addr_infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
        for info in addr_infos:
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                return False, "URL resolves to a non-public IP address."
    except socket.gaierror:
        # In offline unit tests or DNS blips let the HTTP probe handle reachability
        pass
    return True, "ok"


async def verify_career_page(
    client: httpx.AsyncClient,
    *,
    name: str,
    url: str,
    ats_hint: str = "auto",
) -> dict[str, object]:
    """Automated Career Page Verification Agent.

    Checks safety (SSRF/blocked hosts), probes known ATS APIs, or inspects HTML
    for real job-board signals (JSON-LD JobPosting, ATS embeds, job links, career copy).
    Returns: {"is_career_page": bool, "reason": str, "detected_ats": str, "job_count": int}
    """
    safe, safe_reason = is_safe_public_url(url)
    if not safe:
        return {"is_career_page": False, "reason": safe_reason, "detected_ats": "rejected", "job_count": 0}

    detected_ats, cfg = detect_ats_from_url(url) if ats_hint == "auto" else (ats_hint, detect_ats_from_url(url)[1])

    # 1. Known official ATS board -> structured verification
    if detected_ats != "generic_html" and detected_ats in AtsType._value2member_map_ and cfg:
        try:
            company = Company(
                name=name,
                slug=_slugify(name),
                tier=2,
                ats=AtsType(detected_ats),
                ats_config=cfg,
                careers_url=url,
                enabled=True,
            )
            fetcher = get_fetcher(company)
            if fetcher is not None:
                postings = await fetcher(company, client)
                return {
                    "is_career_page": True,
                    "reason": f"Verified official {detected_ats} ATS board ({len(postings)} live postings found).",
                    "detected_ats": f"ats:{detected_ats}",
                    "job_count": len(postings),
                }
        except Exception as exc:
            log.info("ATS probe for %s (%s) returned error, checking HTML: %s", url, detected_ats, exc)

    # 2. Fetch HTML and evaluate career-page signals
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }
    try:
        resp = await client.get(url, headers=headers, follow_redirects=True, timeout=20.0)
    except Exception as exc:
        return {
            "is_career_page": False,
            "reason": f"Could not reach URL ({exc.__class__.__name__}).",
            "detected_ats": "unreachable",
            "job_count": 0,
        }

    if resp.status_code >= 400:
        return {
            "is_career_page": False,
            "reason": f"URL returned HTTP {resp.status_code}.",
            "detected_ats": "unreachable",
            "job_count": 0,
        }

    content_type = (resp.headers.get("content-type") or "").lower()
    if "text/html" not in content_type and "application/xhtml" not in content_type:
        return {
            "is_career_page": False,
            "reason": f"URL is not an HTML career page (content-type: {content_type or 'unknown'}).",
            "detected_ats": "not_html",
            "job_count": 0,
        }

    html = resp.text or ""
    soup = BeautifulSoup(html, "lxml")
    final_url = str(resp.url)
    title_txt = (soup.title.string if soup.title and soup.title.string else "").strip()
    body_txt = soup.get_text(" ", strip=True)[:12000]

    jsonld = _extract_jsonld_jobs(soup, final_url, name, _slugify(name))
    if jsonld:
        return {
            "is_career_page": True,
            "reason": f"Verified career page via Schema.org JobPosting ({len(jsonld)} live postings).",
            "detected_ats": "jsonld",
            "job_count": len(jsonld),
        }

    anchors = _extract_anchor_jobs(soup, final_url, name, _slugify(name))
    if len(anchors) >= 1:
        return {
            "is_career_page": True,
            "reason": f"Verified career page with {len(anchors)} job link(s) detected.",
            "detected_ats": "generic_html",
            "job_count": len(anchors),
        }

    # Check strong JS-rendered career page signals (common for SPAs like Workday / Eightfold / React sites)
    has_path = bool(_CAREER_PATH_RE.search(urlparse(final_url).path))
    has_title_signal = bool(re.search(r"\b(?:careers?|jobs?|openings?|hiring|work with us|join us)\b", title_txt, re.I))
    has_text_signal = len(_CAREER_TEXT_RE.findall(body_txt)) >= 2
    has_ats_embed = bool(_ATS_EMBED_RE.search(html))

    score = (2 if has_path else 0) + (2 if has_title_signal else 0) + (2 if has_text_signal else 0) + (3 if has_ats_embed else 0)
    if score >= 4:
        return {
            "is_career_page": True,
            "reason": (
                f"Verified career portal (signal score {score}/9; JS-rendered page"
                f"{', embedded ATS detected' if has_ats_embed else ''})."
            ),
            "detected_ats": "generic_html",
            "job_count": 0,
        }

    return {
        "is_career_page": False,
        "reason": (
            f"Not detected as a career page (score {score}/9: no JobPosting schema, job links, "
            "ATS embed, or strong career signals found). Skipped."
        ),
        "detected_ats": "not_career_page",
        "job_count": 0,
    }
