"""Clean-room ATS fetcher registry and shared HTTP helpers for FresherRadar IN."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import UTC, date, datetime
from html import unescape
import re
from typing import Any

import httpx

from app.http import is_challenge
from app.models import AtsType, Company, RawPosting

FetchFn = Callable[[Company, httpx.AsyncClient], Awaitable[list[RawPosting]]]

FETCHERS: dict[AtsType, FetchFn] = {}

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


class FetchError(Exception):
    """Raised when an ATS endpoint returns an unexpected status or payload."""


class BlockedError(FetchError):
    """Raised when an endpoint responds with an interactive bot challenge."""


def register(ats: AtsType) -> Callable[[FetchFn], FetchFn]:
    def decorator(fn: FetchFn) -> FetchFn:
        FETCHERS[ats] = fn
        return fn

    return decorator


def get_fetcher(company: Company) -> FetchFn | None:
    return FETCHERS.get(company.ats)


_BLOCK_BREAK_RE = re.compile(r"</?(?:p|div|h[1-6]|br|tr|section|article)\b[^>]*>", re.IGNORECASE)
_LI_OPEN_RE = re.compile(r"<li\b[^>]*>", re.IGNORECASE)


def strip_html(raw: str | None) -> str:
    if not raw:
        return ""
    text = raw
    # Unescape twice to handle double-escaped ATS HTML (e.g. Greenhouse &lt;p&gt;...&amp;nbsp;)
    for _ in range(2):
        un = unescape(text)
        if un == text:
            break
        text = un
    text = _LI_OPEN_RE.sub("\n• ", text)
    text = _BLOCK_BREAK_RE.sub("\n", text)
    text = _HTML_TAG_RE.sub(" ", text)
    text = unescape(text).replace("\xa0", " ")
    lines = [_WS_RE.sub(" ", ln).strip() for ln in text.splitlines()]
    return "\n".join(ln for ln in lines if ln).strip()


def parse_iso_date(value: Any) -> date | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        return dt.astimezone(UTC).date()
    except ValueError:
        if len(value) >= 10:
            try:
                return date.fromisoformat(value[:10])
            except ValueError:
                return None
    return None


def parse_epoch_ms(value: Any) -> date | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
        return None
    return datetime.fromtimestamp(value / 1000.0, tz=UTC).date()


def has_remote(*texts: str | None) -> bool:
    return any(t and "remote" in t.lower() for t in texts)


async def request_json(client: httpx.AsyncClient, method: str, url: str, **kwargs: Any) -> Any:
    resp = await client.request(method, url, **kwargs)
    if is_challenge(resp):
        raise BlockedError(f"Challenge received from {resp.url.host}")
    if resp.status_code != 200:
        raise FetchError(f"HTTP {resp.status_code} from {resp.url.host}")
    try:
        return resp.json()
    except ValueError as exc:
        raise FetchError(f"Invalid JSON from {resp.url.host}") from exc


async def get_json(client: httpx.AsyncClient, url: str, **kwargs: Any) -> Any:
    return await request_json(client, "GET", url, **kwargs)


async def post_json(client: httpx.AsyncClient, url: str, **kwargs: Any) -> Any:
    return await request_json(client, "POST", url, **kwargs)


async def get_text(client: httpx.AsyncClient, url: str) -> str:
    resp = await client.get(url)
    if is_challenge(resp):
        raise BlockedError(f"Challenge received from {resp.url.host}")
    if resp.status_code != 200:
        raise FetchError(f"HTTP {resp.status_code} from {resp.url.host}")
    return resp.text
