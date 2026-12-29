# System Architecture — FresherRadar IN

FresherRadar IN is a dual-mode application (full-stack **FastAPI + SQLite + React** locally/in Docker, and zero-server **Static Browser Mode** on free CDNs like Hugging Face Static Spaces).

## Pipeline Stages

1. **Multi-Source Ingestion** (`backend/app/services/scraper.py`)
   - **Direct Official ATS Fetchers:** Clean-room adapters for Greenhouse, Lever, Ashby, SmartRecruiters, Workday, Workable, Keka, Zoho Recruit, and Freshteam public vendor endpoints.
   - **Public Job Board Adapters:**
     - `unstop.py` — Unstop public JSON API (jobs & internships inline with stipend & deadlines).
     - `internshala.py` — Public IT & Non-IT internship/fresher HTML feeds.
     - `jobspy_adapter.py` — Wrapper around `python-jobspy` (`linkedin`, `indeed`, `naukri`, `glassdoor`, `google`).
     - `startup_feeds.py` — Instahyre JSON search (filtering out `is_sourced` copies), Remotive, and RemoteOK.
   - **User Custom Career Pages** (`generic_career.py`): Auto-detects ATS platforms from pasted URLs; falls back to Schema.org JSON-LD `JobPosting` objects and semantic HTML anchor extraction.

2. **Filtering & Classification** (`backend/app/services/filters.py`)
   - Whole-word India city/remote matching.
   - Multi-tier `RoleType` classification (`internship`, `fresher`, `graduate`, `undergrad`, `apprentice`, `off_campus`).
   - Dual-track `domain` classification (`IT` vs `Non-IT`).
   - Blocks senior roles (`Senior`, `Staff`, `Principal`, `Lead`, `Manager`, `Director`) unless explicitly closing with `Intern`.

3. **Deterministic Enrichment** (`backend/app/services/enrich.py`, `skills.py`)
   - Extracts eligible graduation batches (`2024–2030`), normalized Indian degrees, duration, term, work mode, INR stipend/LPA ranges, experience range, and 65+ canonical tech/domain skills.

4. **Cross-Source Canonical Deduplication** (`backend/app/services/dedup.py`)
   - Computes a normalized fingerprint (`company_key::stemmed_title_key`).
   - Collapses duplicates across aggregators and direct ATS boards while **always promoting the direct official ATS URL** as canonical and tracking `also_seen_on` sources.

5. **Two-Tier Ghost-Job Reality Signal** (`backend/app/services/ghost.py`)
   - **Structural Tier:** `evergreen_posting` (open ≥ 90 days) and `ats_absent` (aggregator listing missing from the company's crawled ATS board, gated by board size & corroboration share).
   - **Outcome Tier:** `silent_applications` (≥ 21 days silent) and `user_reports`.
   - **Invariant:** `CONTRIBUTOR_GATE = 2` distinct reporters required to elevate a listing to `likely`; structural evidence alone can only produce `none` or `possible`.

6. **Matching & AI Router** (`matcher.py`, `ollama_ai.py`)
   - Deterministic 0–100 score: Skills (`45`), Role Type (`15`), Batch (`15`), Degree (`10`), Location (`10`), Trust/Freshness (`5`).
   - Task-based AI router executes `search_parse`, `jd_enrich`, `resume_extract`, and `job_advice` across Groq Cloud models with automatic `429`/timeout failover to local Ollama (`qwen3:4b`, `llama3:latest`, `mistral:7b`).

7. **Persistence & Scheduling** (`db.py`, `scheduler.py`)
   - SQLite (WAL mode) stores `companies`, `jobs`, `health`, `scrape_runs`, `applications`, `application_events`, `ghost_reports`, `user_profile`, `custom_sources`, and `scheduler_state`.
   - Asyncio scheduler runs at **11:00 AM & 11:00 PM IST (`Asia/Kolkata`)**.

8. **Static Snapshot Mode** (`export_static.py`, `staticEngine.ts`, `browserResumeParser.ts`)
   - Exports all open listings, facets, analytics, companies, and run logs to `frontend/public/static-data/*.json`.
   - When built with `VITE_STATIC_MODE=true`, the SPA runs filtering, Top 5 ranking, Kanban tracking (`localStorage`), real PDF/DOCX parsing (`pdfjs-dist` + `mammoth`), and optional BYOK Groq AI completely client-side.
