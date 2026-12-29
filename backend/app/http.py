"""Shared, polite HTTP client with per-host throttling and platform pacing."""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict

import httpx

from app import __version__

log = logging.getLogger(__name__)

USER_AGENT = f"FresherRadarIN/{__version__} (+https://github.com/karnamvenkatachaitanya/fresher-radar-in)"
TIMEOUT_SECONDS = 25.0
MAX_ATTEMPTS = 3
MAX_BACKOFF_SECONDS = 30.0
RATE_LIMIT_FACTOR = 5
MAX_RESPONSE_BYTES = 12 * 1024 * 1024
SHARED_HOST_SUFFIXES = ("eightfold.ai",)
PACED_SUFFIXES = {"myworkdayjobs.com": 1.2, "unstop.com": 1.0}


def pace_group(host: str, paced: dict[str, float]) -> str | None:
    for suffix in paced:
        if host == suffix or host.endswith("." + suffix):
            return suffix
    return None


def throttle_key(host: str) -> str:
    for suffix in SHARED_HOST_SUFFIXES:
        if host == suffix or host.endswith("." + suffix):
            return suffix
    return host


class ResponseTooLarge(httpx.HTTPError):
    """Response body exceeded MAX_RESPONSE_BYTES."""


class _LimitedStream(httpx.AsyncByteStream):
    def __init__(self, inner: httpx.AsyncByteStream, limit: int) -> None:
        self._inner = inner
        self._limit = limit

    async def __aiter__(self):
        seen = 0
        async for chunk in self._inner:
            seen += len(chunk)
            if seen > self._limit:
                raise ResponseTooLarge(f"response larger than {self._limit} bytes")
            yield chunk

    async def aclose(self) -> None:
        await self._inner.aclose()


def _limited(response: httpx.Response, limit: int) -> httpx.Response:
    length = response.headers.get("Content-Length", "")
    if length.isdigit() and int(length) > limit:
        raise ResponseTooLarge(f"response larger than {limit} bytes")
    response.stream = _LimitedStream(response.stream, limit)  # type: ignore[arg-type]
    return response


def _is_retryable(status_code: int) -> bool:
    return status_code == 429 or status_code >= 500


def is_challenge(response: httpx.Response) -> bool:
    return response.headers.get("cf-mitigated", "").strip().lower() == "challenge"


def _retry_after(response: httpx.Response) -> float | None:
    value = response.headers.get("Retry-After", "").strip()
    return float(value) if value.isdigit() else None


class PoliteTransport(httpx.AsyncBaseTransport):
    def __init__(
        self,
        inner: httpx.AsyncBaseTransport | None = None,
        *,
        delay: float = 0.8,
        backoff: float = 1.0,
        max_attempts: int = MAX_ATTEMPTS,
        max_bytes: int = MAX_RESPONSE_BYTES,
        paced: dict[str, float] | None = None,
    ) -> None:
        self._inner = inner or httpx.AsyncHTTPTransport()
        self._max_bytes = max_bytes
        self._delay = delay
        self._backoff = backoff
        self._max_attempts = max_attempts
        self._locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._last_request: dict[str, float] = {}
        self._paced = paced or {}
        self._pace_locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._next_start: dict[str, float] = {}

    async def _wait_for_turn(self, host: str) -> None:
        loop = asyncio.get_running_loop()
        wait = self._last_request.get(host, float("-inf")) + self._delay - loop.time()
        if wait > 0:
            await asyncio.sleep(wait)

    async def _pace(self, host: str) -> None:
        group = pace_group(host, self._paced)
        if group is None:
            return
        async with self._pace_locks[group]:
            loop = asyncio.get_running_loop()
            wait = self._next_start.get(group, float("-inf")) - loop.time()
            if wait > 0:
                await asyncio.sleep(wait)
            self._next_start[group] = loop.time() + self._paced[group]

    def _mark(self, host: str) -> None:
        self._last_request[host] = asyncio.get_running_loop().time()

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        host = throttle_key(request.url.host)
        async with self._locks[host]:
            for attempt in range(self._max_attempts):
                last_attempt = attempt == self._max_attempts - 1
                await self._wait_for_turn(host)
                await self._pace(request.url.host)
                try:
                    response = await self._inner.handle_async_request(request)
                except httpx.TransportError as exc:
                    self._mark(host)
                    if last_attempt:
                        raise
                    log.info("%s %s: %s, retrying", request.method, host, type(exc).__name__)
                    await asyncio.sleep(self._backoff * 2**attempt)
                    continue
                self._mark(host)
                if (
                    last_attempt
                    or is_challenge(response)
                    or not _is_retryable(response.status_code)
                ):
                    return _limited(response, self._max_bytes)
                wait = _retry_after(response)
                if wait is None:
                    factor = RATE_LIMIT_FACTOR if response.status_code == 429 else 1
                    wait = self._backoff * factor * 2**attempt
                await response.aclose()
                log.info("%s %s: HTTP %d, retrying", request.method, host, response.status_code)
                await asyncio.sleep(min(wait, MAX_BACKOFF_SECONDS))
        raise AssertionError("unreachable")

    async def aclose(self) -> None:
        await self._inner.aclose()


def make_client(
    *,
    inner: httpx.AsyncBaseTransport | None = None,
    delay: float = 0.8,
    backoff: float = 1.0,
    timeout: float = TIMEOUT_SECONDS,
) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=PoliteTransport(
            inner, delay=delay, backoff=backoff, paced=PACED_SUFFIXES if delay > 0 else {}
        ),
        headers={"User-Agent": USER_AGENT},
        timeout=timeout,
        follow_redirects=True,
    )
