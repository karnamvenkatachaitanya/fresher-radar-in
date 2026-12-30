"""Async multi-source Scrape Orchestrator for FresherRadar IN."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import UTC, date, datetime
from typing import Any

from app.db import DATA_DIR, DB_PATH, get_conn, upsert_job
from app.fetchers import FetchError, get_fetcher
from app.fetchers.generic_career import fetch_custom_career_page
from app.fetchers.internshala import fetch_internshala
from app.fetchers.jobspy_adapter import DEFAULT_INDIA_QUERIES, scrape_jobspy_sync
from app.fetchers.startup_feeds import fetch_instahyre, fetch_remoteok, fetch_remotive
from app.fetchers.unstop import fetch_unstop
from app.http import make_client
from app.models import AtsType, Company, RawPosting, load_companies
from app.services.dedup import dedup_fingerprint, is_direct_ats
from app.services.enrich import enrich_posting
from app.services.filters import (
    classify_category,
    classify_domain,
    classify_role_type,
    has_high_experience,
    is_early_career,
    is_india_location,
    SENIORITY_BLOCK,
    INTERN_LAST,
)
from app.services.ghost import crosscheck_aggregator_batch

log = logging.getLogger(__name__)

# Active run state (in-memory for live status polling)
_RUN_LOCK = asyncio.Lock()
_CURRENT_RUN: dict[str, Any] = {"running": False, "run_id": None}

FAST_ATS = {
    AtsType.greenhouse,
    AtsType.lever,
    AtsType.ashby,
    AtsType.smartrecruiters,
    AtsType.workable,
    AtsType.freshteam,
    AtsType.keka,
    AtsType.zoho_recruit,
}
HEAVY_ATS = {AtsType.workday, AtsType.eightfold, AtsType.oracle_hcm, AtsType.phenom, AtsType.successfactors}


def get_active_run_state() -> dict[str, Any]:
    return dict(_CURRENT_RUN)


JOBSPY_GROUP_SITES: dict[str, tuple[str, ...]] = {
    "linkedin": ("linkedin",),
    "indeed": ("indeed",),
    "naukri": ("naukri",),
    "glassdoor": ("glassdoor",),
    "google_jobs": ("google",),
    "jobspy_all": ("linkedin", "indeed", "naukri", "glassdoor"),
}


def _select_companies(companies: list[Company], group: str) -> list[Company]:
    enabled = [c for c in companies if c.enabled]
    if group in ("unstop", "internshala", "startups", "custom_pages") or group in JOBSPY_GROUP_SITES:
        return []
    if group == "scheduled_all":
        return [c for c in enabled if c.ats in FAST_ATS or c.ats == AtsType.custom]
    if group == "fast_ats":
        return [c for c in enabled if c.ats in FAST_ATS]
    if group == "big_tech":
        return [c for c in enabled if c.ats == AtsType.custom or c.tier == 1 and c.ats in FAST_ATS]
    if group == "custom":
        return [c for c in enabled if c.ats == AtsType.custom]
    if group == "workday":
        return [c for c in enabled if c.ats == AtsType.workday]
    if group == "heavy_ats":
        return [c for c in enabled if c.ats in HEAVY_ATS]
    if group == "all":
        return enabled
    slugs = {s.strip().lower() for s in group.split(",") if s.strip()}
    return [c for c in enabled if c.slug in slugs]


def _append_log(run_id: int, message: str, logs: list[str]) -> None:
    stamp = datetime.now(UTC).strftime("%H:%M:%S")
    logs.append(f"[{stamp}] {message}")
    if len(logs) > 80:
        del logs[:-80]
    with get_conn(DB_PATH) as conn:
        conn.execute(
            "UPDATE scrape_runs SET log_json = ? WHERE id = ?",
            (json.dumps(logs), run_id),
        )


def _process_raw_posting(
    raw: RawPosting,
    company_name: str,
    company_tag: str | None,
    today_iso: str,
    now_iso: str,
    domain_override: str | None = None,
) -> dict[str, Any]:
    role_type = classify_role_type(raw.title, raw.description, raw.employment_type).value
    category = classify_category(raw.title, raw.department, raw.description).value
    domain = domain_override or classify_domain(category, raw.title, raw.description)
    enr = enrich_posting(
        title=raw.title,
        description=raw.description,
        locations=raw.locations,
        is_remote=raw.is_remote,
        work_mode=raw.work_mode,
        role_type=role_type,
        url=raw.url,
        salary_min=raw.salary_min,
        salary_max=raw.salary_max,
        salary_currency=raw.salary_currency,
        salary_period=raw.salary_period,
    )
    job_id = f"{raw.source}:{raw.company_slug}:{raw.external_id}"
    return {
        "id": job_id,
        "fingerprint": dedup_fingerprint(company_name, raw.title),
        "company": company_name,
        "company_slug": raw.company_slug,
        "company_tag": company_tag,
        "title": raw.title.strip(),
        "domain": domain,
        "role_type": role_type,
        "category": category,
        "locations": raw.locations or (["Remote, India"] if enr["is_remote"] else ["India"]),
        "is_remote": enr["is_remote"],
        "work_mode": enr["work_mode"],
        "url": raw.url,
        "source": raw.source,
        "external_id": raw.external_id,
        "also_seen_on": [],
        "description": (raw.description or "")[:8000] or None,
        "date_posted": raw.date_posted.isoformat() if raw.date_posted else None,
        "application_deadline": raw.application_deadline.isoformat() if raw.application_deadline else None,
        "first_seen": now_iso,
        "last_seen": today_iso,
        "eligible_batches": enr["eligible_batches"],
        "degrees": enr["degrees"],
        "degree_label": enr["degree_label"],
        "term": enr["term"],
        "duration_months": enr["duration_months"],
        "salary_min": enr["salary_min"],
        "salary_max": enr["salary_max"],
        "salary_currency": enr["salary_currency"],
        "salary_period": enr["salary_period"],
        "stipend_label": enr["stipend_label"],
        "experience_min": enr["experience_min"],
        "experience_max": enr["experience_max"],
        "skills": enr["skills"],
        "is_direct_ats": is_direct_ats(raw.source),
    }


def _run_ghost_crosscheck() -> int:
    now_iso = datetime.now(UTC).isoformat()
    with get_conn(DB_PATH) as conn:
        rows = conn.execute("SELECT id, company, title, is_direct_ats FROM jobs WHERE status = 'open'").fetchall()
        direct = [{"id": r["id"], "company": r["company"], "title": r["title"]} for r in rows if r["is_direct_ats"]]
        agg = [{"id": r["id"], "company": r["company"], "title": r["title"]} for r in rows if not r["is_direct_ats"]]
        absent_ids = crosscheck_aggregator_batch(direct, agg)
        # Clear stale stamps on open aggregator postings, then re-stamp current run's verdict
        conn.execute("UPDATE jobs SET ats_absent = 0, ats_absent_checked_at = NULL WHERE status = 'open' AND is_direct_ats = 0")
        for jid in absent_ids:
            conn.execute(
                "UPDATE jobs SET ats_absent = 1, ats_absent_checked_at = ? WHERE id = ?",
                (now_iso, jid),
            )
    return len(absent_ids)


def _is_high_exp_job(job: dict[str, Any]) -> bool:
    exp_min = job.get("experience_min")
    return isinstance(exp_min, int) and exp_min >= 3


async def run_scrape(
    group: str = "fast_ats",
    *,
    unstop_pages: int = 2,
    queries: list[str] | None = None,
    results_wanted: int = 20,
    location: str = "India",
) -> dict[str, Any]:
    if _RUN_LOCK.locked():
        return {"error": "A scrape run is already in progress", "active": get_active_run_state()}

    async with _RUN_LOCK:
        now_iso = datetime.now(UTC).isoformat()
        today_iso = date.today().isoformat()
        companies = load_companies(DATA_DIR / "companies.yaml")
        selected = _select_companies(companies, group)
        include_unstop = group in ("unstop", "all", "scheduled_all")
        include_internshala = group in ("internshala", "all", "scheduled_all")
        include_startups = group in ("startups", "all", "scheduled_all")
        include_custom_pages = group in ("custom_pages", "all", "scheduled_all")
        jobspy_sites: tuple[str, ...] = JOBSPY_GROUP_SITES.get(
            group, ("linkedin", "indeed", "naukri") if group in ("all", "scheduled_all") else ()
        )
        with get_conn(DB_PATH) as conn:
            custom_rows = (
                [dict(r) for r in conn.execute("SELECT * FROM custom_sources WHERE enabled = 1").fetchall()]
                if include_custom_pages
                else []
            )
        total_units = (
            len(selected)
            + (1 if include_unstop else 0)
            + (1 if include_internshala else 0)
            + (3 if include_startups else 0)
            + len(custom_rows)
            + len(jobspy_sites)
        )
        logs: list[str] = []

        with get_conn(DB_PATH) as conn:
            cur = conn.execute(
                """
                INSERT INTO scrape_runs (group_name, status, started_at, companies_total, log_json)
                VALUES (?, 'running', ?, ?, '[]')
                """,
                (group, now_iso, total_units),
            )
            run_id = int(cur.lastrowid)

        _CURRENT_RUN.update({"running": True, "run_id": run_id, "group": group, "done": 0, "total": total_units})
        _append_log(
            run_id,
            f"Started '{group}' (ATS={len(selected)}, custom_pages={len(custom_rows)}, unstop={include_unstop}, internshala={include_internshala}, startups={include_startups}, jobspy={list(jobspy_sites)})",
            logs,
        )

        stats = {
            "done": 0,
            "raw_fetched": 0,
            "kept_india": 0,
            "new_jobs": 0,
            "updated_jobs": 0,
            "deduped_jobs": 0,
            "errors": 0,
        }

        async with make_client(delay=0.15, backoff=0.6, timeout=18.0) as client:
            # 1. Fetch Unstop if included
            if include_unstop:
                try:
                    raw_unstop = await fetch_unstop(client, max_pages=unstop_pages, per_page=100)
                    stats["raw_fetched"] += len(raw_unstop)
                    kept = 0
                    with get_conn(DB_PATH) as conn:
                        for r in raw_unstop:
                            if not is_early_career(r):
                                continue
                            job = _process_raw_posting(r, r.company_name or r.company_slug, None, today_iso, now_iso)
                            if _is_high_exp_job(job):
                                continue
                            kept += 1
                            outcome = upsert_job(conn, job)
                            stats[f"{outcome}_jobs"] += 1
                    stats["kept_india"] += kept
                    _append_log(run_id, f"Unstop OK: {len(raw_unstop)} fetched, {kept} early-career kept", logs)
                except Exception as exc:
                    stats["errors"] += 1
                    _append_log(run_id, f"Unstop FAILED: {exc}", logs)
                finally:
                    stats["done"] += 1
                    _CURRENT_RUN["done"] = stats["done"]

            # 1a. Fetch Internshala (IT & Non-IT internships + fresher jobs)
            if include_internshala:
                try:
                    raw_is, is_notes = await fetch_internshala(client, max_per_feed=18)
                    stats["raw_fetched"] += len(raw_is)
                    kept = 0
                    with get_conn(DB_PATH) as conn:
                        for r in raw_is:
                            job = _process_raw_posting(r, r.company_name or r.company_slug, None, today_iso, now_iso)
                            if _is_high_exp_job(job):
                                continue
                            kept += 1
                            outcome = upsert_job(conn, job)
                            stats[f"{outcome}_jobs"] += 1
                    stats["kept_india"] += kept
                    _append_log(run_id, f"Internshala OK: {len(raw_is)} fetched ({'; '.join(is_notes[:4])})", logs)
                except Exception as exc:
                    stats["errors"] += 1
                    _append_log(run_id, f"Internshala FAILED: {str(exc)[:180]}", logs)
                finally:
                    stats["done"] += 1
                    _CURRENT_RUN["done"] = stats["done"]

            # 1aa. Fetch user-added & verified community career pages concurrently (bounded semaphore)
            if custom_rows:
                custom_sem = asyncio.Semaphore(14)

                async def _fetch_custom_one(src: dict[str, Any]) -> None:
                    async with custom_sem:
                        try:
                            postings, mode_used = await asyncio.wait_for(
                                fetch_custom_career_page(
                                    client,
                                    name=src["name"],
                                    url=src["url"],
                                    ats_hint=src.get("ats_hint") or "auto",
                                ),
                                timeout=18.0,
                            )
                            stats["raw_fetched"] += len(postings)
                            kept = 0
                            with get_conn(DB_PATH) as conn:
                                for r in postings:
                                    # Enforce strict 0–2 yr & seniority gate on community/custom portals too
                                    if has_high_experience(r.title, r.description, r.url):
                                        continue
                                    if SENIORITY_BLOCK.search(r.title) and not INTERN_LAST.search(r.title):
                                        continue
                                    job = _process_raw_posting(
                                        r,
                                        src["name"],
                                        src.get("tag") or "Custom",
                                        today_iso,
                                        now_iso,
                                        domain_override=src["domain"] if src.get("domain") in ("IT", "Non-IT") else None,
                                    )
                                    if _is_high_exp_job(job):
                                        continue
                                    kept += 1
                                    outcome = upsert_job(conn, job)
                                    stats[f"{outcome}_jobs"] += 1
                                conn.execute(
                                    "UPDATE custom_sources SET detected_ats = ?, last_scraped_at = ?, last_count = ?, last_error = NULL WHERE id = ?",
                                    (mode_used, now_iso, kept, src["id"]),
                                )
                            stats["kept_india"] += kept
                            if kept > 0:
                                _append_log(run_id, f"Custom '{src['name']}' ({mode_used}): {kept} roles", logs)
                        except Exception as exc:
                            err_txt = str(exc)[:200] or type(exc).__name__
                            with get_conn(DB_PATH) as conn:
                                conn.execute(
                                    "UPDATE custom_sources SET last_scraped_at = ?, last_error = ? WHERE id = ?",
                                    (now_iso, err_txt, src["id"]),
                                )
                            stats["errors"] += 1
                            _append_log(run_id, f"Custom '{src['name']}' FAILED: {err_txt}", logs)
                        finally:
                            stats["done"] += 1
                            _CURRENT_RUN["done"] = stats["done"]

                await asyncio.gather(*[_fetch_custom_one(src) for src in custom_rows])

            # 1b. Fetch Startup & Remote feeds (Instahyre, Remotive, RemoteOK)
            if include_startups:
                for label, coro in (
                    ("Instahyre", fetch_instahyre(client, company_sizes=("1", "3"), max_pages_per_bucket=1)),
                    ("Remotive", fetch_remotive(client, limit=80)),
                    ("RemoteOK", fetch_remoteok(client)),
                ):
                    try:
                        raw_items = await coro
                        stats["raw_fetched"] += len(raw_items)
                        kept = 0
                        with get_conn(DB_PATH) as conn:
                            for r in raw_items:
                                if label == "Instahyre":
                                    if has_high_experience(r.title, r.description, r.url) or (SENIORITY_BLOCK.search(r.title) and not INTERN_LAST.search(r.title)):
                                        continue
                                    job = _process_raw_posting(r, r.company_name or r.company_slug, "Startup", today_iso, now_iso)
                                    if _is_high_exp_job(job):
                                        continue
                                    kept += 1
                                    outcome = upsert_job(conn, job)
                                    stats[f"{outcome}_jobs"] += 1
                                elif is_early_career(r):
                                    job = _process_raw_posting(r, r.company_name or r.company_slug, "Startup", today_iso, now_iso)
                                    if _is_high_exp_job(job):
                                        continue
                                    kept += 1
                                    outcome = upsert_job(conn, job)
                                    stats[f"{outcome}_jobs"] += 1
                        stats["kept_india"] += kept
                        _append_log(run_id, f"{label} OK: {len(raw_items)} fetched, {kept} kept", logs)
                    except Exception as exc:
                        stats["errors"] += 1
                        _append_log(run_id, f"{label} FAILED: {str(exc)[:180]}", logs)
                    finally:
                        stats["done"] += 1
                        _CURRENT_RUN["done"] = stats["done"]

            # 1c. Fetch JobSpy boards (LinkedIn, Indeed India, Naukri, Glassdoor, Google Jobs)
            if jobspy_sites:
                active_queries = tuple(q.strip() for q in (queries or []) if q.strip()) or DEFAULT_INDIA_QUERIES
                for site in jobspy_sites:
                    try:
                        raw_js, js_notes = await asyncio.to_thread(
                            scrape_jobspy_sync,
                            sites=(site,),
                            queries=active_queries,
                            location=location,
                            results_wanted=results_wanted,
                            hours_old=168,
                        )
                        stats["raw_fetched"] += len(raw_js)
                        kept = 0
                        with get_conn(DB_PATH) as conn:
                            for r in raw_js:
                                if site != "linkedin" and not is_india_location(r.locations, r.is_remote) and "india" not in location.lower():
                                    continue
                                # Hard gate: NEVER allow 3+ yr or senior/manager/leader roles through from JobSpy/Naukri
                                if has_high_experience(r.title, r.description, r.url):
                                    continue
                                if SENIORITY_BLOCK.search(r.title) and not INTERN_LAST.search(r.title):
                                    continue
                                if not is_early_career(r) and not any(k in r.title.lower() for k in ("intern", "fresher", "trainee", "graduate", "junior", "associate", "sde", "analyst", "developer", "engineer", "marketing", "finance", "hr", "sales", "operations", "executive", "coordinator")):
                                    continue
                                job = _process_raw_posting(r, r.company_name or r.company_slug, None, today_iso, now_iso)
                                if _is_high_exp_job(job):
                                    continue
                                kept += 1
                                outcome = upsert_job(conn, job)
                                stats[f"{outcome}_jobs"] += 1
                        stats["kept_india"] += kept
                        _append_log(run_id, f"JobSpy/{site} OK: {len(raw_js)} fetched, {kept} kept ({'; '.join(js_notes[:3])})", logs)
                    except Exception as exc:
                        stats["errors"] += 1
                        _append_log(run_id, f"JobSpy/{site} FAILED: {str(exc)[:180]}", logs)
                    finally:
                        stats["done"] += 1
                        _CURRENT_RUN["done"] = stats["done"]

            # 2. Fetch selected company ATS boards concurrently (bounded semaphore)
            sem = asyncio.Semaphore(16)

            async def _fetch_one(company: Company) -> None:
                fetcher = get_fetcher(company)
                if fetcher is None:
                    stats["done"] += 1
                    return
                async with sem:
                    try:
                        postings = await fetcher(company, client)
                        stats["raw_fetched"] += len(postings)
                        exclude_res = [re.compile(p, re.I) for p in company.exclude_titles]
                        kept_for_co = 0
                        with get_conn(DB_PATH) as conn:
                            for r in postings:
                                if any(p.search(r.title) for p in exclude_res):
                                    continue
                                if not is_india_location(r.locations, r.is_remote):
                                    continue
                                if not is_early_career(r):
                                    continue
                                job = _process_raw_posting(r, company.name, company.tag, today_iso, now_iso)
                                if _is_high_exp_job(job):
                                    continue
                                kept_for_co += 1
                                outcome = upsert_job(conn, job)
                                stats[f"{outcome}_jobs"] += 1
                            conn.execute(
                                """
                                INSERT INTO health (company_slug, last_success, consecutive_failures, last_error, last_count, status, updated_at)
                                VALUES (?, ?, 0, NULL, ?, ?, ?)
                                ON CONFLICT(company_slug) DO UPDATE SET
                                    last_success = excluded.last_success,
                                    consecutive_failures = 0,
                                    last_error = NULL,
                                    last_count = excluded.last_count,
                                    status = excluded.status,
                                    updated_at = excluded.updated_at
                                """,
                                (company.slug, today_iso, kept_for_co, "ok" if kept_for_co > 0 else "empty", datetime.now(UTC).isoformat()),
                            )
                        stats["kept_india"] += kept_for_co
                        if kept_for_co > 0:
                            _append_log(run_id, f"{company.name} ({company.ats.value}): {kept_for_co} India roles", logs)
                    except (FetchError, Exception) as exc:
                        stats["errors"] += 1
                        err_msg = str(exc)[:240]
                        with get_conn(DB_PATH) as conn:
                            conn.execute(
                                """
                                INSERT INTO health (company_slug, consecutive_failures, last_error, status, updated_at)
                                VALUES (?, 1, ?, 'error', ?)
                                ON CONFLICT(company_slug) DO UPDATE SET
                                    consecutive_failures = health.consecutive_failures + 1,
                                    last_error = excluded.last_error,
                                    status = 'error',
                                    updated_at = excluded.updated_at
                                """,
                                (company.slug, err_msg, datetime.now(UTC).isoformat()),
                            )
                        _append_log(run_id, f"{company.name} FAILED: {err_msg}", logs)
                    finally:
                        stats["done"] += 1
                        _CURRENT_RUN["done"] = stats["done"]
                        with get_conn(DB_PATH) as conn:
                            conn.execute(
                                """
                                UPDATE scrape_runs SET
                                    companies_done = ?, raw_fetched = ?, kept_india = ?,
                                    new_jobs = ?, updated_jobs = ?, deduped_jobs = ?, errors_count = ?
                                WHERE id = ?
                                """,
                                (
                                    stats["done"], stats["raw_fetched"], stats["kept_india"],
                                    stats["new_jobs"], stats["updated_jobs"], stats["deduped_jobs"],
                                    stats["errors"], run_id,
                                ),
                            )

            if selected:
                await asyncio.gather(*[_fetch_one(c) for c in selected])

        absent_count = _run_ghost_crosscheck()
        _append_log(run_id, f"Ghost cross-check complete: {absent_count} aggregator listings flagged ats_absent", logs)

        finished_iso = datetime.now(UTC).isoformat()
        with get_conn(DB_PATH) as conn:
            conn.execute(
                """
                UPDATE scrape_runs SET
                    status = 'completed', finished_at = ?, companies_done = ?,
                    raw_fetched = ?, kept_india = ?, new_jobs = ?, updated_jobs = ?,
                    deduped_jobs = ?, errors_count = ?, log_json = ?
                WHERE id = ?
                """,
                (
                    finished_iso, stats["done"], stats["raw_fetched"], stats["kept_india"],
                    stats["new_jobs"], stats["updated_jobs"], stats["deduped_jobs"],
                    stats["errors"], json.dumps(logs), run_id,
                ),
            )
        _CURRENT_RUN.update({"running": False, "run_id": run_id})
        return {"run_id": run_id, "group": group, "ats_absent_flagged": absent_count, **stats}
