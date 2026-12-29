"""12-hour automated scheduler (11:00 AM & 11:00 PM IST daily).

Runs inside the FastAPI lifespan using Asia/Kolkata wall-clock time.
Also persists enabled state, last run time, and next run time in SQLite.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from app.db import DB_PATH, get_conn
from app.services.scraper import run_scrape

log = logging.getLogger(__name__)

try:
    IST = ZoneInfo("Asia/Kolkata")
except Exception:
    IST = UTC  # fallback if tzdata missing, though tzdata is installed

SCHEDULE_HOURS_IST = (11, 23)  # 11:00 AM IST & 11:00 PM IST

_TASK: asyncio.Task[None] | None = None
_STOP_EVENT = asyncio.Event()


def compute_next_run_ist(now: datetime | None = None) -> datetime:
    current = (now or datetime.now(IST)).astimezone(IST)
    candidates: list[datetime] = []
    for day_offset in (0, 1):
        base = (current + timedelta(days=day_offset)).replace(minute=0, second=0, microsecond=0)
        for hr in SCHEDULE_HOURS_IST:
            cand = base.replace(hour=hr)
            if cand > current:
                candidates.append(cand)
    return min(candidates)


def get_scheduler_status() -> dict[str, Any]:
    with get_conn(DB_PATH) as conn:
        row = conn.execute("SELECT * FROM scheduler_state WHERE id = 1").fetchone()
    enabled = bool(row["enabled"]) if row else True
    nxt = compute_next_run_ist()
    return {
        "enabled": enabled,
        "schedule_label": "Every 12 hours — 11:00 AM & 11:00 PM IST",
        "hours_ist": list(SCHEDULE_HOURS_IST),
        "timezone": "Asia/Kolkata",
        "next_run_ist": nxt.strftime("%Y-%m-%d %I:%M %p IST"),
        "next_run_iso": nxt.isoformat(),
        "last_run_at": row["last_run_at"] if row else None,
        "last_run_summary": row["last_run_summary"] if row else None,
        "running_loop": _TASK is not None and not _TASK.done(),
    }


def set_scheduler_enabled(enabled: bool) -> dict[str, Any]:
    now_iso = datetime.now(UTC).isoformat()
    nxt_iso = compute_next_run_ist().isoformat()
    with get_conn(DB_PATH) as conn:
        conn.execute(
            "UPDATE scheduler_state SET enabled = ?, next_run_at = ?, updated_at = ? WHERE id = 1",
            (int(enabled), nxt_iso, now_iso),
        )
    return get_scheduler_status()


async def execute_scheduled_scrape() -> dict[str, Any]:
    """Run the full 12-hour IT + Non-IT refresh cycle."""
    log.info("Scheduler triggering 12-hour refresh (Unstop + Internshala + Startups + JobSpy + Custom Pages)...")
    res = await run_scrape(
        "scheduled_all",
        unstop_pages=2,
        queries=[
            "software engineer intern",
            "software engineer fresher",
            "data analyst intern",
            "marketing intern fresher",
            "hr finance business development intern",
        ],
        results_wanted=15,
        location="India",
    )
    summary = (
        f"New: {res.get('new_jobs', 0)} · Updated: {res.get('updated_jobs', 0)} · "
        f"Deduped: {res.get('deduped_jobs', 0)} · Errors: {res.get('errors', 0)}"
    )
    now_ist = datetime.now(IST).strftime("%Y-%m-%d %I:%M %p IST")
    nxt_iso = compute_next_run_ist().isoformat()
    with get_conn(DB_PATH) as conn:
        conn.execute(
            "UPDATE scheduler_state SET last_run_at = ?, last_run_summary = ?, next_run_at = ?, updated_at = ? WHERE id = 1",
            (now_ist, summary, nxt_iso, datetime.now(UTC).isoformat()),
        )
    return res


async def _scheduler_loop() -> None:
    log.info("12-hour IST scheduler started (11:00 AM & 11:00 PM IST).")
    while not _STOP_EVENT.is_set():
        nxt = compute_next_run_ist()
        with get_conn(DB_PATH) as conn:
            conn.execute(
                "UPDATE scheduler_state SET next_run_at = ? WHERE id = 1",
                (nxt.isoformat(),),
            )
        wait_seconds = max(5.0, (nxt - datetime.now(IST)).total_seconds())
        try:
            await asyncio.wait_for(_STOP_EVENT.wait(), timeout=wait_seconds)
            break
        except asyncio.TimeoutError:
            status = get_scheduler_status()
            if status["enabled"]:
                try:
                    await execute_scheduled_scrape()
                except Exception as exc:
                    log.exception("Scheduled scrape failed: %s", exc)


def start_scheduler() -> None:
    global _TASK
    if _TASK is not None and not _TASK.done():
        return
    _STOP_EVENT.clear()
    _TASK = asyncio.create_task(_scheduler_loop())


async def stop_scheduler() -> None:
    global _TASK
    _STOP_EVENT.set()
    if _TASK is not None and not _TASK.done():
        _TASK.cancel()
        try:
            await _TASK
        except asyncio.CancelledError:
            pass
    _TASK = None
