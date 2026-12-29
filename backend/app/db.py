"""SQLite database schema and persistence layer for FresherRadar IN."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterator

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DB_PATH = DATA_DIR / "fresher_radar.db"


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def init_db(db_path: Path = DB_PATH) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.executescript(
            """
            PRAGMA journal_mode=WAL;
            PRAGMA foreign_keys=ON;

            CREATE TABLE IF NOT EXISTS companies (
                slug TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                tier INTEGER NOT NULL DEFAULT 2,
                tag TEXT,
                ats TEXT NOT NULL,
                careers_url TEXT,
                enabled INTEGER NOT NULL DEFAULT 0,
                ats_config_json TEXT NOT NULL DEFAULT '{}'
            );

            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                fingerprint TEXT NOT NULL,
                company TEXT NOT NULL,
                company_slug TEXT NOT NULL,
                company_tag TEXT,
                title TEXT NOT NULL,
                role_type TEXT NOT NULL DEFAULT 'internship',
                category TEXT NOT NULL DEFAULT 'other',
                locations_json TEXT NOT NULL DEFAULT '[]',
                is_remote INTEGER NOT NULL DEFAULT 0,
                work_mode TEXT NOT NULL DEFAULT 'unknown',
                url TEXT NOT NULL,
                source TEXT NOT NULL,
                external_id TEXT NOT NULL,
                also_seen_on_json TEXT NOT NULL DEFAULT '[]',
                description TEXT,
                date_posted TEXT,
                application_deadline TEXT,
                first_seen TEXT NOT NULL,
                last_seen TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'open',
                closed_at TEXT,
                eligible_batches_json TEXT NOT NULL DEFAULT '[]',
                degrees_json TEXT NOT NULL DEFAULT '[]',
                degree_label TEXT,
                term TEXT NOT NULL DEFAULT 'unknown',
                duration_months INTEGER,
                salary_min INTEGER,
                salary_max INTEGER,
                salary_currency TEXT,
                salary_period TEXT,
                stipend_label TEXT,
                experience_min INTEGER,
                experience_max INTEGER,
                skills_json TEXT NOT NULL DEFAULT '[]',
                ats_absent INTEGER NOT NULL DEFAULT 0,
                ats_absent_checked_at TEXT,
                is_direct_ats INTEGER NOT NULL DEFAULT 1,
                updated_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_jobs_fingerprint ON jobs(fingerprint);
            CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
            CREATE INDEX IF NOT EXISTS idx_jobs_role_type ON jobs(role_type);
            CREATE INDEX IF NOT EXISTS idx_jobs_category ON jobs(category);
            CREATE INDEX IF NOT EXISTS idx_jobs_source ON jobs(source);
            CREATE INDEX IF NOT EXISTS idx_jobs_company_slug ON jobs(company_slug);

            CREATE TABLE IF NOT EXISTS health (
                company_slug TEXT PRIMARY KEY,
                last_success TEXT,
                consecutive_failures INTEGER NOT NULL DEFAULT 0,
                last_error TEXT,
                last_count INTEGER,
                status TEXT NOT NULL DEFAULT 'unknown',
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS scrape_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                group_name TEXT NOT NULL,
                status TEXT NOT NULL,
                started_at TEXT NOT NULL,
                finished_at TEXT,
                companies_total INTEGER NOT NULL DEFAULT 0,
                companies_done INTEGER NOT NULL DEFAULT 0,
                raw_fetched INTEGER NOT NULL DEFAULT 0,
                kept_india INTEGER NOT NULL DEFAULT 0,
                new_jobs INTEGER NOT NULL DEFAULT 0,
                updated_jobs INTEGER NOT NULL DEFAULT 0,
                deduped_jobs INTEGER NOT NULL DEFAULT 0,
                errors_count INTEGER NOT NULL DEFAULT 0,
                log_json TEXT NOT NULL DEFAULT '[]'
            );

            CREATE TABLE IF NOT EXISTS applications (
                job_id TEXT PRIMARY KEY REFERENCES jobs(id) ON DELETE CASCADE,
                stage TEXT NOT NULL DEFAULT 'saved',
                applied_date TEXT,
                follow_up_date TEXT,
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS application_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
                event_type TEXT NOT NULL,
                detail TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS ghost_reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
                reporter_id TEXT NOT NULL,
                reason TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(job_id, reporter_id)
            );

            CREATE TABLE IF NOT EXISTS user_profile (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                name TEXT NOT NULL DEFAULT 'Indian Student / Fresher',
                degree TEXT,
                batch_year INTEGER,
                skills_json TEXT NOT NULL DEFAULT '[]',
                preferred_locations_json TEXT NOT NULL DEFAULT '[]',
                target_role_types_json TEXT NOT NULL DEFAULT '["internship", "fresher", "graduate", "undergrad"]',
                resume_text TEXT,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS custom_sources (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                url TEXT NOT NULL UNIQUE,
                tag TEXT DEFAULT 'Custom',
                domain TEXT NOT NULL DEFAULT 'IT',
                ats_hint TEXT NOT NULL DEFAULT 'auto',
                detected_ats TEXT,
                enabled INTEGER NOT NULL DEFAULT 1,
                last_scraped_at TEXT,
                last_count INTEGER DEFAULT 0,
                last_error TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS scheduler_state (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                enabled INTEGER NOT NULL DEFAULT 1,
                last_run_at TEXT,
                last_run_summary TEXT,
                next_run_at TEXT,
                updated_at TEXT NOT NULL
            );
            """
        )
        # Safe schema migration: add `domain` column to existing jobs table if missing
        cols = {r[1] for r in conn.execute("PRAGMA table_info(jobs)").fetchall()}
        if "domain" not in cols:
            conn.execute("ALTER TABLE jobs ADD COLUMN domain TEXT NOT NULL DEFAULT 'IT'")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_jobs_domain ON jobs(domain)")
            # Backfill existing rows cleanly
            from app.services.filters import classify_domain
            for jid, cat, title in conn.execute("SELECT id, category, title FROM jobs").fetchall():
                dom = classify_domain(cat, title)
                conn.execute("UPDATE jobs SET domain = ? WHERE id = ?", (dom, jid))

        conn.execute(
            """
            INSERT OR IGNORE INTO user_profile (id, name, skills_json, preferred_locations_json, target_role_types_json, updated_at)
            VALUES (1, 'Fresher Profile', '["Python", "SQL", "Git", "DSA"]', '["Bengaluru", "Hyderabad", "Pune", "Remote"]', '["internship", "fresher", "graduate", "undergrad"]', ?)
            """,
            (_now_iso(),),
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO scheduler_state (id, enabled, updated_at)
            VALUES (1, 1, ?)
            """,
            (_now_iso(),),
        )
        conn.commit()


@contextmanager
def get_conn(db_path: Path = DB_PATH) -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(db_path, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _parse_json_list(raw: str | None) -> list[Any]:
    if not raw:
        return []
    try:
        val = json.loads(raw)
        return val if isinstance(val, list) else []
    except json.JSONDecodeError:
        return []


def row_to_job_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "fingerprint": row["fingerprint"],
        "company": row["company"],
        "company_slug": row["company_slug"],
        "company_tag": row["company_tag"],
        "title": row["title"],
        "domain": row["domain"] if "domain" in row.keys() else "IT",
        "role_type": row["role_type"],
        "category": row["category"],
        "locations": _parse_json_list(row["locations_json"]),
        "is_remote": bool(row["is_remote"]),
        "work_mode": row["work_mode"],
        "url": row["url"],
        "source": row["source"],
        "external_id": row["external_id"],
        "also_seen_on": _parse_json_list(row["also_seen_on_json"]),
        "description": row["description"],
        "date_posted": row["date_posted"],
        "application_deadline": row["application_deadline"],
        "first_seen": row["first_seen"],
        "last_seen": row["last_seen"],
        "status": row["status"],
        "closed_at": row["closed_at"],
        "eligible_batches": _parse_json_list(row["eligible_batches_json"]),
        "degrees": _parse_json_list(row["degrees_json"]),
        "degree_label": row["degree_label"],
        "term": row["term"],
        "duration_months": row["duration_months"],
        "salary_min": row["salary_min"],
        "salary_max": row["salary_max"],
        "salary_currency": row["salary_currency"],
        "salary_period": row["salary_period"],
        "stipend_label": row["stipend_label"],
        "experience_min": row["experience_min"],
        "experience_max": row["experience_max"],
        "skills": _parse_json_list(row["skills_json"]),
        "ats_absent": bool(row["ats_absent"]),
        "ats_absent_checked_at": row["ats_absent_checked_at"],
        "is_direct_ats": bool(row["is_direct_ats"]),
        "updated_at": row["updated_at"],
    }


def upsert_job(conn: sqlite3.Connection, job: dict[str, Any]) -> str:
    """Upsert job using fingerprint deduplication; returns 'new', 'updated', or 'deduped'."""
    now = _now_iso()
    existing_by_id = conn.execute("SELECT id, also_seen_on_json, source, description, skills_json FROM jobs WHERE id = ?", (job["id"],)).fetchone()
    if existing_by_id:
        seen = set(_parse_json_list(existing_by_id["also_seen_on_json"]))
        seen.update(job.get("also_seen_on") or [])
        desc = job.get("description") or existing_by_id["description"]
        skills = job.get("skills") or _parse_json_list(existing_by_id["skills_json"])
        conn.execute(
            """
            UPDATE jobs SET
                last_seen = ?, status = 'open', closed_at = NULL,
                locations_json = ?, is_remote = ?, work_mode = ?,
                description = ?, also_seen_on_json = ?,
                domain = ?, role_type = ?, category = ?,
                eligible_batches_json = ?, degrees_json = ?, degree_label = ?,
                term = ?, duration_months = ?,
                salary_min = COALESCE(?, salary_min),
                salary_max = COALESCE(?, salary_max),
                salary_currency = COALESCE(?, salary_currency),
                salary_period = COALESCE(?, salary_period),
                stipend_label = COALESCE(?, stipend_label),
                experience_min = COALESCE(?, experience_min),
                experience_max = COALESCE(?, experience_max),
                skills_json = ?,
                application_deadline = COALESCE(?, application_deadline),
                updated_at = ?
            WHERE id = ?
            """,
            (
                job["last_seen"],
                json.dumps(job.get("locations") or []),
                int(bool(job.get("is_remote"))),
                job.get("work_mode") or "unknown",
                desc,
                json.dumps(sorted(seen)),
                job.get("domain") or "IT",
                job["role_type"],
                job["category"],
                json.dumps(job.get("eligible_batches") or []),
                json.dumps(job.get("degrees") or []),
                job.get("degree_label"),
                job.get("term") or "unknown",
                job.get("duration_months"),
                job.get("salary_min"),
                job.get("salary_max"),
                job.get("salary_currency"),
                job.get("salary_period"),
                job.get("stipend_label"),
                job.get("experience_min"),
                job.get("experience_max"),
                json.dumps(skills),
                job.get("application_deadline"),
                now,
                job["id"],
            ),
        )
        return "updated"

    # Cross-source fingerprint dedup
    fp_row = conn.execute(
        "SELECT id, source, also_seen_on_json, is_direct_ats, description, salary_min, salary_max, salary_currency, salary_period, stipend_label FROM jobs WHERE fingerprint = ? AND status = 'open' LIMIT 1",
        (job["fingerprint"],),
    ).fetchone()
    if fp_row:
        seen = set(_parse_json_list(fp_row["also_seen_on_json"]))
        seen.add(fp_row["source"])
        seen.add(job["source"])
        seen.discard(job["source"] if job.get("is_direct_ats") and not fp_row["is_direct_ats"] else fp_row["source"])
        # If incoming is direct ATS and stored is aggregator -> promote direct ATS URL!
        if job.get("is_direct_ats") and not fp_row["is_direct_ats"]:
            conn.execute(
                """
                UPDATE jobs SET
                    url = ?, source = ?, external_id = ?, is_direct_ats = 1,
                    also_seen_on_json = ?,
                    description = COALESCE(?, description),
                    salary_min = COALESCE(?, salary_min),
                    salary_max = COALESCE(?, salary_max),
                    salary_currency = COALESCE(?, salary_currency),
                    salary_period = COALESCE(?, salary_period),
                    stipend_label = COALESCE(?, stipend_label),
                    last_seen = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    job["url"], job["source"], job["external_id"],
                    json.dumps(sorted(seen)),
                    job.get("description"),
                    job.get("salary_min"), job.get("salary_max"),
                    job.get("salary_currency"), job.get("salary_period"),
                    job.get("stipend_label"),
                    job["last_seen"], now, fp_row["id"],
                ),
            )
        else:
            conn.execute(
                """
                UPDATE jobs SET
                    also_seen_on_json = ?,
                    description = COALESCE(description, ?),
                    salary_min = COALESCE(salary_min, ?),
                    salary_max = COALESCE(salary_max, ?),
                    salary_currency = COALESCE(salary_currency, ?),
                    salary_period = COALESCE(salary_period, ?),
                    stipend_label = COALESCE(stipend_label, ?),
                    last_seen = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    json.dumps(sorted(seen)),
                    job.get("description"),
                    job.get("salary_min"), job.get("salary_max"),
                    job.get("salary_currency"), job.get("salary_period"),
                    job.get("stipend_label"),
                    job["last_seen"], now, fp_row["id"],
                ),
            )
        return "deduped"

    conn.execute(
        """
        INSERT INTO jobs (
            id, fingerprint, company, company_slug, company_tag, title, domain, role_type, category,
            locations_json, is_remote, work_mode, url, source, external_id, also_seen_on_json,
            description, date_posted, application_deadline, first_seen, last_seen, status,
            eligible_batches_json, degrees_json, degree_label, term, duration_months,
            salary_min, salary_max, salary_currency, salary_period, stipend_label,
            experience_min, experience_max, skills_json, is_direct_ats, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            job["id"],
            job["fingerprint"],
            job["company"],
            job["company_slug"],
            job.get("company_tag"),
            job["title"],
            job.get("domain") or "IT",
            job["role_type"],
            job["category"],
            json.dumps(job.get("locations") or []),
            int(bool(job.get("is_remote"))),
            job.get("work_mode") or "unknown",
            job["url"],
            job["source"],
            job["external_id"],
            json.dumps(job.get("also_seen_on") or []),
            job.get("description"),
            job.get("date_posted"),
            job.get("application_deadline"),
            job["first_seen"],
            job["last_seen"],
            json.dumps(job.get("eligible_batches") or []),
            json.dumps(job.get("degrees") or []),
            job.get("degree_label"),
            job.get("term") or "unknown",
            job.get("duration_months"),
            job.get("salary_min"),
            job.get("salary_max"),
            job.get("salary_currency"),
            job.get("salary_period"),
            job.get("stipend_label"),
            job.get("experience_min"),
            job.get("experience_max"),
            json.dumps(job.get("skills") or []),
            int(bool(job.get("is_direct_ats", True))),
            now,
        ),
    )
    return "new"
