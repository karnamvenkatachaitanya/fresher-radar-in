"""FastAPI backend for FresherRadar IN — Intelligent Job Scraper for Indian Freshers, Grads & Undergrads."""

from __future__ import annotations

import asyncio
import json
import logging
from collections import Counter
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.db import DB_PATH, get_conn, init_db, row_to_job_dict, upsert_job
from app.fetchers.generic_career import detect_ats_from_url, fetch_custom_career_page, verify_career_page
from app.http import make_client
from app.models import ApplicationStage
from app.services.ghost import (
    SILENT_APPLIED_DAYS,
    GhostEvidence,
    classify_ghost,
    days_open,
)
from app.services.matcher import compute_match, extract_text_from_file, parse_resume_skills
from app.services.ollama_ai import (
    advise_on_job,
    enrich_job_with_ollama,
    extract_resume_profile_ollama,
    get_ollama_status,
    parse_natural_search,
)
from app.services.scheduler import (
    execute_scheduled_scrape,
    get_scheduler_status,
    set_scheduler_enabled,
    start_scheduler,
    stop_scheduler,
)
from app.services.scraper import _process_raw_posting, get_active_run_state, run_scrape
from app.services.seed import seed_database
from app.services.skills import ALL_SKILLS, normalize_skill_list
from app.services.telegram import send_telegram_digest

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db(DB_PATH)
    seed_database(DB_PATH)
    start_scheduler()
    try:
        yield
    finally:
        await stop_scheduler()


app = FastAPI(
    title="FresherRadar IN API",
    version="1.0.0",
    description="Intelligent job scraper, ghost-job detector, CV matcher, and application tracker for Indian freshers, graduates, and undergraduates.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _load_profile(conn) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM user_profile WHERE id = 1").fetchone()
    if not row:
        return {"name": "Fresher Profile", "skills": [], "preferred_locations": [], "target_role_types": []}
    return {
        "name": row["name"],
        "degree": row["degree"],
        "batch_year": row["batch_year"],
        "skills": json.loads(row["skills_json"] or "[]"),
        "preferred_locations": json.loads(row["preferred_locations_json"] or "[]"),
        "target_role_types": json.loads(row["target_role_types_json"] or "[]"),
        "resume_text": row["resume_text"],
        "updated_at": row["updated_at"],
    }


def _enrich_job_response(conn, job: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
    age = days_open(job.get("date_posted"), job.get("first_seen"))
    job["age_days"] = age

    # Gather outcome evidence (distinct contributors across reports + silent applications)
    report_rows = conn.execute(
        "SELECT reporter_id FROM ghost_reports WHERE job_id = ?", (job["id"],)
    ).fetchall()
    report_ids = {r["reporter_id"] for r in report_rows}

    silent_count = 0
    app_row = conn.execute("SELECT * FROM applications WHERE job_id = ?", (job["id"],)).fetchone()
    if app_row and app_row["stage"] == "applied" and app_row["applied_date"]:
        try:
            d_app = date.fromisoformat(app_row["applied_date"][:10])
            if (date.today() - d_app).days >= SILENT_APPLIED_DAYS:
                silent_count += 1
        except ValueError:
            pass

    checked_at = None
    if job.get("ats_absent_checked_at"):
        try:
            checked_at = datetime.fromisoformat(job["ats_absent_checked_at"])
        except ValueError:
            checked_at = None

    ev = GhostEvidence(
        age_days=age,
        status=job.get("status", "open"),
        ats_absent=bool(job.get("ats_absent")),
        ats_absent_checked_at=checked_at,
        silent_count=silent_count,
        report_count=len(report_ids),
        distinct_contributors=len(report_ids) + (1 if silent_count > 0 and "local-user" not in report_ids else 0),
    )
    job["ghost_signal"] = classify_ghost(ev)
    job["match"] = compute_match(profile, job)
    job["application_stage"] = app_row["stage"] if app_row else None
    return job


# ---------- Request Models ----------


class ProfileUpdate(BaseModel):
    name: str = "Fresher Profile"
    degree: str | None = None
    batch_year: int | None = Field(default=None, ge=2020, le=2035)
    skills: list[str] = Field(default_factory=list)
    preferred_locations: list[str] = Field(default_factory=list)
    target_role_types: list[str] = Field(default_factory=list)
    resume_text: str | None = None


class ResumeParseRequest(BaseModel):
    text: str


class ApplicationUpsert(BaseModel):
    stage: ApplicationStage = ApplicationStage.saved
    applied_date: str | None = None
    follow_up_date: str | None = None
    notes: str = ""


class GhostReportRequest(BaseModel):
    reporter_id: str = "local-user"
    reason: str = "No response after applying"


class ScrapeRequest(BaseModel):
    group: str = "fast_ats"
    unstop_pages: int = Field(default=2, ge=1, le=6)
    queries: list[str] | None = None
    results_wanted: int = Field(default=20, ge=5, le=50)
    location: str = "India"


class AISearchRequest(BaseModel):
    query: str
    model: str | None = None


class AIModelRequest(BaseModel):
    model: str | None = None


class CustomSourceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    url: str = Field(pattern=r"^https?://\S+$")
    tag: str = "Custom"
    domain: str = Field(default="IT", pattern=r"^(IT|Non-IT)$")
    ats_hint: str = "auto"


class SchedulerToggle(BaseModel):
    enabled: bool


class TelegramAlertRequest(BaseModel):
    bot_token: str | None = None
    chat_id: str | None = None
    role_type: str | None = None
    min_fit: int = 0
    limit: int = Field(default=10, ge=1, le=20)


# ---------- Health & Summary ----------


@app.get("/api/health")
def health_check():
    with get_conn(DB_PATH) as conn:
        open_jobs = conn.execute("SELECT COUNT(*) FROM jobs WHERE status = 'open'").fetchone()[0]
        it_jobs = conn.execute("SELECT COUNT(*) FROM jobs WHERE status = 'open' AND domain = 'IT'").fetchone()[0]
        non_it_jobs = conn.execute("SELECT COUNT(*) FROM jobs WHERE status = 'open' AND domain = 'Non-IT'").fetchone()[0]
        companies = conn.execute("SELECT COUNT(*) FROM companies").fetchone()[0]
        enabled = conn.execute("SELECT COUNT(*) FROM companies WHERE enabled = 1").fetchone()[0]
        custom_cnt = conn.execute("SELECT COUNT(*) FROM custom_sources WHERE enabled = 1").fetchone()[0]
        apps = conn.execute("SELECT COUNT(*) FROM applications").fetchone()[0]
        direct_ats = conn.execute("SELECT COUNT(*) FROM jobs WHERE status = 'open' AND is_direct_ats = 1").fetchone()[0]
        unstop_cnt = conn.execute("SELECT COUNT(*) FROM jobs WHERE status = 'open' AND source = 'unstop'").fetchone()[0]
        distinct_sources = conn.execute("SELECT COUNT(DISTINCT source) FROM jobs WHERE status = 'open'").fetchone()[0]
    return {
        "status": "ok",
        "service": "FresherRadar IN",
        "open_jobs": open_jobs,
        "it_jobs": it_jobs,
        "non_it_jobs": non_it_jobs,
        "direct_ats_jobs": direct_ats,
        "unstop_jobs": unstop_cnt,
        "distinct_sources": distinct_sources,
        "companies_total": companies,
        "companies_enabled": enabled,
        "custom_pages_count": custom_cnt,
        "tracked_applications": apps,
        "active_scrape": get_active_run_state(),
        "scheduler": get_scheduler_status(),
    }


@app.get("/api/recommendations")
def get_top_recommendations():
    """Always returns Top 5 recommended open roles: Top 3 IT + Top 2 Non-IT."""
    with get_conn(DB_PATH) as conn:
        profile = _load_profile(conn)
        rows = conn.execute("SELECT * FROM jobs WHERE status = 'open'").fetchall()
        jobs = [_enrich_job_response(conn, row_to_job_dict(r), profile) for r in rows]

    def _rank_key(j: dict[str, Any]):
        ghost_ok = 1 if j["ghost_signal"]["level"] == "none" else 0
        has_pay = 1 if j.get("stipend_label") else 0
        direct_bonus = 2 if j.get("is_direct_ats") else 0
        fit = j["match"]["score"] or 0
        freshness = max(0, 30 - j["age_days"])
        return (ghost_ok, fit + direct_bonus + (4 if has_pay else 0) + (freshness * 0.25), -j["age_days"])

    it_pool = sorted([j for j in jobs if j.get("domain") == "IT"], key=_rank_key, reverse=True)
    non_it_pool = sorted([j for j in jobs if j.get("domain") == "Non-IT"], key=_rank_key, reverse=True)

    # Deduplicate by company inside top picks so recommendations feel diverse
    def _pick_diverse(pool: list[dict[str, Any]], k: int) -> list[dict[str, Any]]:
        picked: list[dict[str, Any]] = []
        seen_co: set[str] = set()
        for item in pool:
            if item["company_slug"] in seen_co:
                continue
            picked.append(item)
            seen_co.add(item["company_slug"])
            if len(picked) >= k:
                return picked
        for item in pool:
            if item not in picked:
                picked.append(item)
            if len(picked) >= k:
                break
        return picked

    top_it = _pick_diverse(it_pool, 3)
    top_non_it = _pick_diverse(non_it_pool, 2)
    return {
        "data": {
            "it": top_it,
            "non_it": top_non_it,
            "combined": top_it + top_non_it,
            "counts": {"it_total": len(it_pool), "non_it_total": len(non_it_pool)},
        }
    }


# ---------- Jobs Discovery ----------


@app.get("/api/jobs")
def list_jobs(
    q: str | None = Query(default=None),
    domain: str | None = Query(default=None, description="IT | Non-IT"),
    role_type: str | None = Query(default=None),
    category: str | None = Query(default=None),
    location: str | None = Query(default=None),
    batch: int | None = Query(default=None),
    degree: str | None = Query(default=None),
    source: str | None = Query(default=None),
    source_kind: str | None = Query(default=None, description="direct_ats | aggregator"),
    company_tag: str | None = Query(default=None),
    work_mode: str | None = Query(default=None),
    ghost_filter: str | None = Query(default=None, description="clean | warned"),
    skill: str | None = Query(default=None),
    min_fit: int = Query(default=0, ge=0, le=100),
    sort: str = Query(default="fit", description="fit | newest | salary | trust"),
    limit: int = Query(default=60, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    clauses = ["status = 'open'"]
    params: list[Any] = []

    if q:
        like = f"%{q.strip().lower()}%"
        clauses.append("(LOWER(title) LIKE ? OR LOWER(company) LIKE ? OR LOWER(COALESCE(description, '')) LIKE ? OR LOWER(skills_json) LIKE ?)")
        params.extend([like, like, like, like])
    if domain in ("IT", "Non-IT"):
        clauses.append("domain = ?")
        params.append(domain)
    if role_type:
        clauses.append("role_type = ?")
        params.append(role_type)
    if category:
        clauses.append("category = ?")
        params.append(category)
    if location:
        clauses.append("LOWER(locations_json) LIKE ?")
        params.append(f"%{location.strip().lower()}%")
    if batch:
        clauses.append("eligible_batches_json LIKE ?")
        params.append(f"%{batch}%")
    if degree:
        clauses.append("LOWER(COALESCE(degree_label, '')) LIKE ?")
        params.append(f"%{degree.strip().lower()}%")
    if source:
        clauses.append("source = ?")
        params.append(source)
    if source_kind == "direct_ats":
        clauses.append("is_direct_ats = 1")
    elif source_kind == "aggregator":
        clauses.append("is_direct_ats = 0")
    if company_tag:
        clauses.append("company_tag = ?")
        params.append(company_tag)
    if work_mode:
        clauses.append("work_mode = ?")
        params.append(work_mode)
    if skill:
        clauses.append("LOWER(skills_json) LIKE ?")
        params.append(f"%{skill.strip().lower()}%")

    sql = f"SELECT * FROM jobs WHERE {' AND '.join(clauses)}"

    with get_conn(DB_PATH) as conn:
        profile = _load_profile(conn)
        rows = conn.execute(sql, params).fetchall()
        jobs = [_enrich_job_response(conn, row_to_job_dict(r), profile) for r in rows]

    if ghost_filter == "clean":
        jobs = [j for j in jobs if j["ghost_signal"]["level"] == "none"]
    elif ghost_filter == "warned":
        jobs = [j for j in jobs if j["ghost_signal"]["level"] in ("possible", "likely")]

    if min_fit > 0:
        jobs = [j for j in jobs if (j["match"]["score"] or 0) >= min_fit]

    if sort == "fit":
        jobs.sort(key=lambda j: (j["match"]["score"] or 0, -j["age_days"]), reverse=True)
    elif sort == "newest":
        jobs.sort(key=lambda j: (j.get("date_posted") or j.get("first_seen") or ""), reverse=True)
    elif sort == "salary":
        jobs.sort(key=lambda j: (j.get("salary_max") or j.get("salary_min") or 0, j["match"]["score"] or 0), reverse=True)
    elif sort == "trust":
        jobs.sort(key=lambda j: (j["ghost_signal"]["trust_score"], -j["age_days"]), reverse=True)

    total = len(jobs)
    page = jobs[offset : offset + limit]
    return {"data": page, "meta": {"total": total, "limit": limit, "offset": offset}}


@app.get("/api/jobs/{job_id:path}")
def get_job_detail(job_id: str):
    with get_conn(DB_PATH) as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Job not found")
        profile = _load_profile(conn)
        job = _enrich_job_response(conn, row_to_job_dict(row), profile)
        app_row = conn.execute("SELECT * FROM applications WHERE job_id = ?", (job_id,)).fetchone()
        events = conn.execute(
            "SELECT * FROM application_events WHERE job_id = ? ORDER BY id DESC", (job_id,)
        ).fetchall()
        job["application"] = dict(app_row) if app_row else None
        job["events"] = [dict(e) for e in events]
    return {"data": job}


@app.post("/api/jobs/{job_id:path}/report-ghost")
def report_ghost(job_id: str, payload: GhostReportRequest):
    now_iso = datetime.now(UTC).isoformat()
    with get_conn(DB_PATH) as conn:
        if not conn.execute("SELECT id FROM jobs WHERE id = ?", (job_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Job not found")
        conn.execute(
            """
            INSERT INTO ghost_reports (job_id, reporter_id, reason, created_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(job_id, reporter_id) DO UPDATE SET reason = excluded.reason, created_at = excluded.created_at
            """,
            (job_id, payload.reporter_id, payload.reason[:300], now_iso),
        )
        profile = _load_profile(conn)
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        job = _enrich_job_response(conn, row_to_job_dict(row), profile)
    return {"data": {"job_id": job_id, "ghost_signal": job["ghost_signal"]}}


# ---------- Facets & Analytics ----------


@app.get("/api/facets")
def get_facets():
    with get_conn(DB_PATH) as conn:
        rows = conn.execute("SELECT role_type, category, source, company_tag, work_mode, eligible_batches_json, degrees_json, locations_json, skills_json FROM jobs WHERE status = 'open'").fetchall()
    role_types = Counter()
    categories = Counter()
    sources = Counter()
    tags = Counter()
    work_modes = Counter()
    batches = Counter()
    degrees = Counter()
    cities = Counter()
    skills = Counter()

    major_cities = (
        "Bengaluru", "Bangalore", "Hyderabad", "Pune", "Mumbai", "Gurugram",
        "Gurgaon", "Noida", "Chennai", "Delhi", "Kolkata", "Ahmedabad", "Remote",
    )
    for r in rows:
        role_types[r["role_type"]] += 1
        categories[r["category"]] += 1
        sources[r["source"]] += 1
        if r["company_tag"]:
            tags[r["company_tag"]] += 1
        work_modes[r["work_mode"]] += 1
        for b in json.loads(r["eligible_batches_json"] or "[]"):
            batches[str(b)] += 1
        for d in json.loads(r["degrees_json"] or "[]"):
            degrees[d] += 1
        locs = " ".join(json.loads(r["locations_json"] or "[]"))
        for c in major_cities:
            if c.lower() in locs.lower():
                norm = "Bengaluru" if c == "Bangalore" else "Gurugram" if c == "Gurgaon" else c
                cities[norm] += 1
        for s in json.loads(r["skills_json"] or "[]"):
            skills[s] += 1

    return {
        "role_types": role_types.most_common(),
        "categories": categories.most_common(),
        "sources": sources.most_common(),
        "company_tags": tags.most_common(),
        "work_modes": work_modes.most_common(),
        "batches": sorted(batches.items()),
        "degrees": degrees.most_common(),
        "cities": cities.most_common(12),
        "skills": skills.most_common(30),
        "all_known_skills": ALL_SKILLS,
    }


@app.get("/api/analytics")
def get_analytics():
    with get_conn(DB_PATH) as conn:
        rows = conn.execute("SELECT * FROM jobs WHERE status = 'open'").fetchall()
        profile = _load_profile(conn)
        jobs = [_enrich_job_response(conn, row_to_job_dict(r), profile) for r in rows]
        total_companies = conn.execute("SELECT COUNT(*) FROM companies").fetchone()[0]
        enabled_companies = conn.execute("SELECT COUNT(*) FROM companies WHERE enabled = 1").fetchone()[0]
        ats_breakdown = Counter(
            r["ats"] for r in conn.execute("SELECT ats FROM companies WHERE enabled = 1").fetchall()
        )

    skill_counts = Counter()
    category_counts = Counter()
    role_counts = Counter()
    batch_counts = Counter()
    city_counts = Counter()
    tag_counts = Counter()
    ghost_counts = Counter()
    source_counts = Counter()
    fresh_7d = 0
    with_salary = 0

    for j in jobs:
        for s in j["skills"]:
            skill_counts[s] += 1
        category_counts[j["category"]] += 1
        role_counts[j["role_type"]] += 1
        for b in j["eligible_batches"]:
            batch_counts[str(b)] += 1
        locs = " ".join(j["locations"]).lower()
        for city in ("Bengaluru", "Hyderabad", "Pune", "Mumbai", "Noida", "Gurugram", "Chennai", "Delhi", "Remote"):
            if city.lower() in locs or (city == "Bengaluru" and "bangalore" in locs) or (city == "Gurugram" and "gurgaon" in locs):
                city_counts[city] += 1
        if j.get("company_tag"):
            tag_counts[j["company_tag"]] += 1
        ghost_counts[j["ghost_signal"]["level"]] += 1
        source_counts[j["source"]] += 1
        if j["age_days"] <= 7:
            fresh_7d += 1
        if j.get("stipend_label"):
            with_salary += 1

    avg_fit = round(sum((j["match"]["score"] or 0) for j in jobs) / len(jobs), 1) if jobs else 0
    return {
        "summary": {
            "total_open": len(jobs),
            "fresh_7d": fresh_7d,
            "with_salary": with_salary,
            "avg_fit_score": avg_fit,
            "companies_total": total_companies,
            "companies_enabled": enabled_companies,
            "unique_companies_hiring": len({j["company_slug"] for j in jobs}),
        },
        "top_skills": [{"name": k, "count": v} for k, v in skill_counts.most_common(18)],
        "categories": [{"name": k, "count": v} for k, v in category_counts.most_common()],
        "role_types": [{"name": k, "count": v} for k, v in role_counts.most_common()],
        "batches": [{"name": k, "count": v} for k, v in sorted(batch_counts.items())],
        "cities": [{"name": k, "count": v} for k, v in city_counts.most_common(10)],
        "company_tags": [{"name": k, "count": v} for k, v in tag_counts.most_common()],
        "ghost_levels": [{"name": k, "count": v} for k, v in ghost_counts.items()],
        "sources": [{"name": k, "count": v} for k, v in source_counts.most_common()],
        "ats_coverage": [{"name": k, "count": v} for k, v in ats_breakdown.most_common()],
    }


# ---------- User Profile & Resume Parser ----------


@app.get("/api/profile")
def get_profile():
    with get_conn(DB_PATH) as conn:
        return {"data": _load_profile(conn)}


@app.put("/api/profile")
def update_profile(payload: ProfileUpdate):
    now_iso = datetime.now(UTC).isoformat()
    skills = normalize_skill_list(payload.skills)
    with get_conn(DB_PATH) as conn:
        conn.execute(
            """
            UPDATE user_profile SET
                name = ?, degree = ?, batch_year = ?, skills_json = ?,
                preferred_locations_json = ?, target_role_types_json = ?,
                resume_text = ?, updated_at = ?
            WHERE id = 1
            """,
            (
                payload.name,
                payload.degree,
                payload.batch_year,
                json.dumps(skills),
                json.dumps(payload.preferred_locations),
                json.dumps(payload.target_role_types),
                payload.resume_text,
                now_iso,
            ),
        )
        return {"data": _load_profile(conn)}


@app.post("/api/profile/parse-resume")
def parse_resume(payload: ResumeParseRequest):
    return {"data": parse_resume_skills(payload.text)}


@app.post("/api/profile/upload-resume")
async def upload_resume(
    file: UploadFile = File(...),
    use_ai: bool = Form(default=True),
):
    """Upload a PDF, DOCX, TXT, or MD resume, extract student details, and auto-fill profile."""
    filename = file.filename or "resume.txt"
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File too large (max 10 MB).")

    try:
        text = extract_text_from_file(filename, content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Could not read resume file: {exc}") from exc

    if len(text.strip()) < 15:
        raise HTTPException(
            status_code=422,
            detail="Could not extract readable text from this file. Please try a text-based PDF, DOCX, or TXT resume.",
        )

    # 1. Fast deterministic extraction
    det = parse_resume_skills(text)
    parser_mode = "deterministic"
    ai_model = None

    merged_name = det.get("detected_name")
    merged_degree = det.get("detected_degree")
    merged_batch = det.get("detected_batch")
    merged_skills = list(det.get("skills") or [])
    merged_locs = list(det.get("detected_locations") or [])
    merged_roles = list(det.get("detected_role_types") or ["internship", "fresher", "graduate", "undergrad"])

    # 2. Optional local Ollama enrichment (gracefully falls back if offline/slow)
    if use_ai:
        try:
            ai_res = await extract_resume_profile_ollama(text)
            ai_p = ai_res.get("profile") or {}
            ai_model = ai_res.get("model")
            parser_mode = f"ollama:{ai_model}"

            if isinstance(ai_p.get("name"), str) and ai_p["name"].strip():
                merged_name = ai_p["name"].strip()
            allowed_degrees = {"B.Tech / B.E.", "M.Tech / M.E.", "MCA", "BCA", "B.Sc", "M.Sc", "MBA", "PhD"}
            if ai_p.get("degree") in allowed_degrees:
                merged_degree = ai_p["degree"]
            b = ai_p.get("batch_year")
            if isinstance(b, int) and 2024 <= b <= 2030:
                merged_batch = b
            if isinstance(ai_p.get("skills"), list):
                merged_skills = normalize_skill_list(merged_skills + [str(s) for s in ai_p["skills"] if s])
            allowed_cities = {"Bengaluru", "Hyderabad", "Pune", "Mumbai", "Noida", "Gurugram", "Chennai", "Delhi", "Remote"}
            ai_locs = [c for c in (ai_p.get("preferred_locations") or []) if c in allowed_cities]
            if ai_locs:
                merged_locs = list(dict.fromkeys(ai_locs + merged_locs))
            allowed_roles = {"internship", "fresher", "graduate", "undergrad", "apprentice", "off_campus"}
            ai_roles = [r for r in (ai_p.get("target_role_types") or []) if r in allowed_roles]
            if ai_roles:
                merged_roles = list(dict.fromkeys(ai_roles))
        except Exception as exc:
            log.info("Ollama resume assist skipped (%s); using deterministic extraction.", exc)

    merged_skills = normalize_skill_list(merged_skills)

    # 3. Auto-save extracted profile straight to SQLite so all job fit scores update immediately!
    now_iso = datetime.now(UTC).isoformat()
    with get_conn(DB_PATH) as conn:
        current = _load_profile(conn)
        final_name = merged_name or current.get("name") or "Fresher Profile"
        final_degree = merged_degree or current.get("degree")
        final_batch = merged_batch or current.get("batch_year")
        final_skills = merged_skills if merged_skills else (current.get("skills") or [])
        final_locs = merged_locs if merged_locs else (current.get("preferred_locations") or [])
        final_roles = merged_roles if merged_roles else (current.get("target_role_types") or [])

        conn.execute(
            """
            UPDATE user_profile SET
                name = ?, degree = ?, batch_year = ?, skills_json = ?,
                preferred_locations_json = ?, target_role_types_json = ?,
                resume_text = ?, updated_at = ?
            WHERE id = 1
            """,
            (
                final_name,
                final_degree,
                final_batch,
                json.dumps(final_skills),
                json.dumps(final_locs),
                json.dumps(final_roles),
                text[:12000],
                now_iso,
            ),
        )
        saved_profile = _load_profile(conn)

    return {
        "data": {
            "filename": filename,
            "parser_mode": parser_mode,
            "ai_model": ai_model,
            "extracted": {
                "name": merged_name,
                "email": det.get("detected_email"),
                "phone": det.get("detected_phone"),
                "degree": merged_degree,
                "batch_year": merged_batch,
                "skills_count": len(merged_skills),
                "skills": merged_skills,
                "preferred_locations": merged_locs,
                "target_role_types": merged_roles,
            },
            "profile": saved_profile,
        }
    }


# ---------- Application Tracker (Kanban + Event Ledger) ----------


@app.get("/api/applications")
def list_applications():
    with get_conn(DB_PATH) as conn:
        profile = _load_profile(conn)
        rows = conn.execute(
            """
            SELECT a.*, j.id AS j_id
            FROM applications a
            JOIN jobs j ON j.id = a.job_id
            ORDER BY a.updated_at DESC
            """
        ).fetchall()
        results = []
        for r in rows:
            jrow = conn.execute("SELECT * FROM jobs WHERE id = ?", (r["job_id"],)).fetchone()
            job = _enrich_job_response(conn, row_to_job_dict(jrow), profile)
            events = conn.execute(
                "SELECT * FROM application_events WHERE job_id = ? ORDER BY id DESC LIMIT 10",
                (r["job_id"],),
            ).fetchall()
            silent_days = 0
            is_silent = False
            if r["stage"] == "applied" and r["applied_date"]:
                try:
                    silent_days = max(0, (date.today() - date.fromisoformat(r["applied_date"][:10])).days)
                    is_silent = silent_days >= SILENT_APPLIED_DAYS
                except ValueError:
                    pass
            results.append(
                {
                    "job_id": r["job_id"],
                    "stage": r["stage"],
                    "applied_date": r["applied_date"],
                    "follow_up_date": r["follow_up_date"],
                    "notes": r["notes"],
                    "created_at": r["created_at"],
                    "updated_at": r["updated_at"],
                    "silent_days": silent_days,
                    "is_silent": is_silent,
                    "job": job,
                    "events": [dict(e) for e in events],
                }
            )
    return {"data": results}


@app.post("/api/applications/{job_id:path}")
def upsert_application(job_id: str, payload: ApplicationUpsert):
    now_iso = datetime.now(UTC).isoformat()
    today_iso = date.today().isoformat()
    with get_conn(DB_PATH) as conn:
        if not conn.execute("SELECT id FROM jobs WHERE id = ?", (job_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Job not found")
        existing = conn.execute("SELECT stage FROM applications WHERE job_id = ?", (job_id,)).fetchone()
        applied_date = payload.applied_date
        if payload.stage == ApplicationStage.applied and not applied_date:
            applied_date = today_iso
        if existing:
            old_stage = existing["stage"]
            conn.execute(
                """
                UPDATE applications SET stage = ?, applied_date = COALESCE(?, applied_date),
                    follow_up_date = ?, notes = ?, updated_at = ?
                WHERE job_id = ?
                """,
                (payload.stage.value, applied_date, payload.follow_up_date, payload.notes, now_iso, job_id),
            )
            if old_stage != payload.stage.value:
                conn.execute(
                    "INSERT INTO application_events (job_id, event_type, detail, created_at) VALUES (?, 'stage_change', ?, ?)",
                    (job_id, f"Moved from {old_stage} → {payload.stage.value}", now_iso),
                )
        else:
            conn.execute(
                """
                INSERT INTO applications (job_id, stage, applied_date, follow_up_date, notes, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (job_id, payload.stage.value, applied_date, payload.follow_up_date, payload.notes, now_iso, now_iso),
            )
            conn.execute(
                "INSERT INTO application_events (job_id, event_type, detail, created_at) VALUES (?, 'created', ?, ?)",
                (job_id, f"Added to tracker ({payload.stage.value})", now_iso),
            )
    return {"data": {"job_id": job_id, "stage": payload.stage.value, "applied_date": applied_date}}


@app.delete("/api/applications/{job_id:path}")
def delete_application(job_id: str):
    with get_conn(DB_PATH) as conn:
        conn.execute("DELETE FROM applications WHERE job_id = ?", (job_id,))
    return {"data": {"deleted": True, "job_id": job_id}}


# ---------- Companies & Health ----------


@app.get("/api/companies")
def list_companies(enabled_only: bool = False, ats: str | None = None):
    clauses = ["1=1"]
    params: list[Any] = []
    if enabled_only:
        clauses.append("c.enabled = 1")
    if ats:
        clauses.append("c.ats = ?")
        params.append(ats)
    sql = f"""
        SELECT c.slug, c.name, c.tier, c.tag, c.ats, c.careers_url, c.enabled,
               h.last_success, h.consecutive_failures, h.last_error, h.last_count, h.status AS health_status,
               (SELECT COUNT(*) FROM jobs j WHERE j.company_slug = c.slug AND j.status = 'open') AS open_jobs
        FROM companies c
        LEFT JOIN health h ON h.company_slug = c.slug
        WHERE {' AND '.join(clauses)}
        ORDER BY c.enabled DESC, open_jobs DESC, c.tier ASC, c.name ASC
    """
    with get_conn(DB_PATH) as conn:
        rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
    return {"data": rows, "meta": {"total": len(rows)}}


# ---------- Live Scrape Orchestrator ----------


@app.get("/api/scrape/status")
def scrape_status():
    return {"data": get_active_run_state()}


@app.get("/api/scrape/runs")
def list_scrape_runs(limit: int = Query(default=15, ge=1, le=50)):
    with get_conn(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT * FROM scrape_runs ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    data = []
    for r in rows:
        item = dict(r)
        item["logs"] = json.loads(item.pop("log_json", "[]") or "[]")
        data.append(item)
    return {"data": data}


@app.post("/api/scrape/run")
async def trigger_scrape(payload: ScrapeRequest, background_tasks: BackgroundTasks):
    state = get_active_run_state()
    if state.get("running"):
        return {"data": {"started": False, "reason": "Scrape already running", "active": state}}
    background_tasks.add_task(
        run_scrape,
        payload.group,
        unstop_pages=payload.unstop_pages,
        queries=payload.queries,
        results_wanted=payload.results_wanted,
        location=payload.location,
    )
    await asyncio.sleep(0.05)
    return {"data": {"started": True, "group": payload.group, "active": get_active_run_state()}}


# ---------- Local Ollama AI Intelligence ----------


@app.get("/api/ai/status")
async def ai_status():
    return {"data": await get_ollama_status()}


@app.post("/api/ai/search")
async def ai_search(payload: AISearchRequest):
    try:
        res = await parse_natural_search(payload.query, model=payload.model)
        return {"data": res}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/api/ai/advise/{job_id:path}")
async def ai_advise(job_id: str, payload: AIModelRequest):
    with get_conn(DB_PATH) as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Job not found")
        profile = _load_profile(conn)
        job = _enrich_job_response(conn, row_to_job_dict(row), profile)
    try:
        res = await advise_on_job(job, profile, model=payload.model)
        return {"data": res}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/api/ai/enrich/{job_id:path}")
async def ai_enrich(job_id: str, payload: AIModelRequest):
    with get_conn(DB_PATH) as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Job not found")
        job = row_to_job_dict(row)
    try:
        res = await enrich_job_with_ollama(job, model=payload.model)
        return {"data": res}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


# ---------- User-Added Custom Career Pages ----------


@app.get("/api/custom-sources")
def list_custom_sources():
    with get_conn(DB_PATH) as conn:
        rows = [
            dict(r)
            for r in conn.execute("SELECT * FROM custom_sources ORDER BY id DESC").fetchall()
        ]
    return {"data": rows}


@app.post("/api/custom-sources")
async def add_custom_source(payload: CustomSourceCreate):
    clean_url = payload.url.strip()
    clean_name = payload.name.strip()
    with get_conn(DB_PATH) as conn:
        existing = conn.execute("SELECT id FROM custom_sources WHERE url = ?", (clean_url,)).fetchone()
        if existing:
            raise HTTPException(status_code=409, detail="This career page URL is already added.")

    async with make_client(delay=0.2, backoff=0.4, timeout=20.0) as client:
        verdict = await verify_career_page(
            client,
            name=clean_name,
            url=clean_url,
            ats_hint=payload.ats_hint,
        )
    if not verdict["is_career_page"]:
        raise HTTPException(
            status_code=422,
            detail=f"Skipped — not verified as a career page: {verdict['reason']}",
        )

    detected = str(verdict["detected_ats"] or detect_ats_from_url(clean_url)[0])
    now_iso = datetime.now(UTC).isoformat()
    with get_conn(DB_PATH) as conn:
        cur = conn.execute(
            """
            INSERT INTO custom_sources (name, url, tag, domain, ats_hint, detected_ats, enabled, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (clean_name, clean_url, payload.tag.strip() or "Custom", payload.domain, payload.ats_hint, detected, now_iso),
        )
        row = conn.execute("SELECT * FROM custom_sources WHERE id = ?", (cur.lastrowid,)).fetchone()
    out = dict(row)
    out["verification"] = verdict
    return {"data": out}


@app.post("/api/custom-sources/{source_id}/scrape")
async def scrape_single_custom_source(source_id: int):
    with get_conn(DB_PATH) as conn:
        src = conn.execute("SELECT * FROM custom_sources WHERE id = ?", (source_id,)).fetchone()
        if not src:
            raise HTTPException(status_code=404, detail="Custom career page not found")
        src_dict = dict(src)

    now_iso = datetime.now(UTC).isoformat()
    today_iso = date.today().isoformat()
    new_cnt = 0
    upd_cnt = 0
    dedup_cnt = 0
    try:
        async with make_client(delay=0.3, backoff=0.5, timeout=22.0) as client:
            postings, mode_used = await fetch_custom_career_page(
                client,
                name=src_dict["name"],
                url=src_dict["url"],
                ats_hint=src_dict.get("ats_hint") or "auto",
            )
        with get_conn(DB_PATH) as conn:
            for r in postings:
                job = _process_raw_posting(
                    r,
                    src_dict["name"],
                    src_dict.get("tag") or "Custom",
                    today_iso,
                    now_iso,
                    domain_override=src_dict["domain"] if src_dict.get("domain") in ("IT", "Non-IT") else None,
                )
                outcome = upsert_job(conn, job)
                if outcome == "new":
                    new_cnt += 1
                elif outcome == "updated":
                    upd_cnt += 1
                else:
                    dedup_cnt += 1
            conn.execute(
                "UPDATE custom_sources SET detected_ats = ?, last_scraped_at = ?, last_count = ?, last_error = NULL WHERE id = ?",
                (mode_used, now_iso, len(postings), source_id),
            )
        return {
            "data": {
                "id": source_id,
                "mode": mode_used,
                "fetched": len(postings),
                "new_jobs": new_cnt,
                "updated_jobs": upd_cnt,
                "deduped_jobs": dedup_cnt,
            }
        }
    except Exception as exc:
        err_txt = str(exc)[:220]
        with get_conn(DB_PATH) as conn:
            conn.execute(
                "UPDATE custom_sources SET last_scraped_at = ?, last_error = ? WHERE id = ?",
                (now_iso, err_txt, source_id),
            )
        raise HTTPException(status_code=502, detail=f"Scrape failed: {err_txt}") from exc


@app.delete("/api/custom-sources/{source_id}")
def delete_custom_source(source_id: int):
    with get_conn(DB_PATH) as conn:
        conn.execute("DELETE FROM custom_sources WHERE id = ?", (source_id,))
    return {"data": {"deleted": True, "id": source_id}}


# ---------- 12-Hour Scheduler (11:00 AM & 11:00 PM IST) ----------


@app.get("/api/scheduler/status")
def scheduler_status():
    return {"data": get_scheduler_status()}


@app.post("/api/scheduler/toggle")
def scheduler_toggle(payload: SchedulerToggle):
    return {"data": set_scheduler_enabled(payload.enabled)}


@app.post("/api/scheduler/run-now")
async def scheduler_run_now(background_tasks: BackgroundTasks):
    state = get_active_run_state()
    if state.get("running"):
        return {"data": {"started": False, "reason": "Scrape already running"}}
    background_tasks.add_task(execute_scheduled_scrape)
    await asyncio.sleep(0.05)
    return {"data": {"started": True, "scheduler": get_scheduler_status()}}


# ---------- Telegram Alert Digest ----------


@app.post("/api/alerts/telegram")
async def send_alert_digest(payload: TelegramAlertRequest):
    with get_conn(DB_PATH) as conn:
        profile = _load_profile(conn)
        clause = "WHERE status = 'open'"
        params: list[Any] = []
        if payload.role_type:
            clause += " AND role_type = ?"
            params.append(payload.role_type)
        rows = conn.execute(f"SELECT * FROM jobs {clause}", params).fetchall()
        jobs = [_enrich_job_response(conn, row_to_job_dict(r), profile) for r in rows]

    jobs = [j for j in jobs if (j["match"]["score"] or 0) >= payload.min_fit and j["ghost_signal"]["level"] == "none"]
    jobs.sort(key=lambda j: (j["match"]["score"] or 0, -j["age_days"]), reverse=True)
    result = await send_telegram_digest(
        jobs[: payload.limit],
        bot_token=payload.bot_token,
        chat_id=payload.chat_id,
    )
    return {"data": result}


# ---------- Production Static SPA Serving (Hugging Face Docker Space / Single Container) ----------

_STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
if _STATIC_DIR.exists():
    _assets = _STATIC_DIR / "assets"
    if _assets.exists():
        app.mount("/assets", StaticFiles(directory=str(_assets)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found")
        target = _STATIC_DIR / full_path
        if full_path and target.is_file():
            return FileResponse(str(target))
        index = _STATIC_DIR / "index.html"
        if index.exists():
            return FileResponse(str(index))
        raise HTTPException(status_code=404, detail="Frontend build not found")
