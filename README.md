<div align="center">

# FresherRadar IN

### Intelligent Job Scraper, Ghost-Job Detector & Career Matcher for Indian Freshers, Graduates & Undergraduates

[![Live Demo](https://img.shields.io/badge/Live_Demo-Hugging_Face_Space-2FD47A?style=for-the-badge)](https://venkatachaitanya-fresher.static.hf.space)
[![License: MIT](https://img.shields.io/badge/License-MIT-1A5D47?style=for-the-badge)](LICENSE)
[![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![React 18](https://img.shields.io/badge/React-18_+_TypeScript-141414?style=for-the-badge&logo=react&logoColor=61DAFB)](https://react.dev/)

**Every Indian IT & Non-IT internship, fresher, and graduate opening — aggregated from 22+ sources and 243+ official company career portals, deduplicated, trust-scored, and matched to your resume.**

[Live App](https://venkatachaitanya-fresher.static.hf.space) · [Architecture](docs/ARCHITECTURE.md) · [API Reference](docs/API.md) · [Deployment Guide](docs/DEPLOYMENT.md)

</div>

---

## Key Features

- **22+ Live Job Sources & 243+ Official Career Pages**
  - **Direct ATS Portals:** Clean-room adapters for Greenhouse, Lever, Ashby, SmartRecruiters, Workday, Workable, Keka, Zoho Recruit, and Freshteam public endpoints (curated India-hiring employers in `backend/data/companies.yaml`, expandable directly from the UI).
  - **Indian & Global Job Boards:** Unstop public API, Internshala (IT & Non-IT), Instahyre, Remotive, RemoteOK, and **JobSpy** (`LinkedIn`, `Indeed India`, `Naukri`, `Glassdoor India`, `Google Jobs`).
  - **Custom Career Pages:** Paste *any* company career URL — auto-detects supported ATS boards or extracts openings via Schema.org JSON-LD `JobPosting` / HTML link parsing.
- **Dual-Track IT & Non-IT Intelligence**
  - Automatically classifies every posting into `IT` or `Non-IT`, role tiers (`internship`, `fresher`, `graduate`, `undergrad`, `apprentice`, `off_campus`), categories, graduation batches (`2024–2030`), Indian degrees (`B.Tech / B.E.`, `M.Tech`, `MCA`, `BCA`, `B.Sc`, `M.Sc`, `MBA`, `PhD`), INR stipends/CTC, work modes, and 65+ normalized skills.
- **Curated Discovery Sections**
  - **Today’s Five Strongest Matches** (`3 IT + 2 Non-IT` obsidian spotlight tiles)
  - **High Pay Opportunities** (ranked by annualized INR CTC/stipend)
  - **Best Roles Right Now** (Fit Score × Verified Direct ATS × Freshness)
  - **Top MNCs Hiring** & **Top Startups & High-Growth**
- **Cross-Source Deduplication**
  - Collapses reposts across boards into a single canonical listing, always prioritizing the **official direct ATS apply URL**.
- **Two-Tier Ghost-Job Reality Signal**
  - Combines **structural evidence** (`evergreen_posting`, `ats_absent` with corroboration gating) and **outcome evidence** (`silent_applications`, `user_reports` with `CONTRIBUTOR_GATE = 2`). Structural evidence alone never flags a role as `likely` ghost.
- **Resume Upload Auto-Fill & Deterministic Fit Scoring**
  - Upload **PDF**, **DOCX**, **TXT**, or **MD** resumes (locally via `pypdf`/`python-docx` in backend mode, or 100% in-browser via **`pdfjs-dist` + `mammoth`** in static mode).
  - Computes transparent 0–100 Fit Scores across Skills (`45`), Role Type (`15`), Batch (`15`), Degree (`10`), Location (`10`), and Trust/Freshness (`5`).
- **Task-Based AI Router (Groq ↔ Local Ollama Failover)**
  - Routes fast vs. deep tasks across Groq Cloud models and automatically fails over to local **Ollama (`qwen3:4b`, `llama3:latest`, `mistral:7b`)** on HTTP `429` rate limits, timeouts, or errors.
- **One-Click Formatted Job Sharing**
  - Every card features a split **`[ Apply Direct ↗ | Share ]`** button that copies a clean bold Unicode post ready for WhatsApp, Telegram, or LinkedIn (and triggers native Web Share on mobile).
- **12-Hour Automated Scheduler & Application Tracker**
  - Built-in **11:00 AM & 11:00 PM IST** scheduler, optional Windows Task Scheduler script, GitHub Actions cron workflow, Kanban Application Pipeline (`saved → applied → oa → interview → offer / rejected / ghosted`), Market Insights charts, and Telegram Digest builder.

---

## Architecture Overview

```mermaid
flowchart LR
    A["Direct ATS Portals<br/>(243+ MNCs & Startups)"] --> C["Async Scraper Orchestrator"]
    B["Job Boards & Custom URLs<br/>(LinkedIn, Indeed, Naukri,<br/>Internshala, Unstop, Instahyre)"] --> C
    C --> D["Filter, Enrich &<br/>IT / Non-IT Classifier"]
    D --> E["Canonical Deduplicator<br/>(Official ATS Link Wins)"]
    E --> F["Two-Tier Ghost-Job<br/>Cross-Check Engine"]
    F --> G[("SQLite Database<br/>(WAL Mode)")]
    G --> H["FastAPI REST API<br/>+ Task-Based AI Router"]
    H --> I["React + TypeScript SPA<br/>(Live & Static Modes)"]
    G --> J["Static JSON Exporter<br/>(HF Free Static Space)"]
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for full module details.

---

## Intelligent AI Model Routing

| Task | Primary | Secondary | Automatic Failover (`429` / Error / Timeout) |
| :--- | :--- | :--- | :--- |
| **`search_parse`** (fast JSON) | `groq:llama-3.1-8b-instant` | `groq:llama-3.3-70b-versatile` | `ollama:qwen3:4b` → `llama3:latest` → `mistral:7b` |
| **`jd_enrich`** (extraction) | `groq:llama-3.1-8b-instant` | `groq:llama-3.3-70b-versatile` | `ollama:qwen3:4b` → `llama3:latest` → `mistral:7b` |
| **`resume_extract`** (profile) | `groq:llama-3.3-70b-versatile` | `groq:llama-3.1-8b-instant` | `ollama:qwen3:4b` → `llama3:latest` → `mistral:7b` |
| **`job_advice`** (coaching) | `groq:llama-3.3-70b-versatile` | `groq:llama-3.1-8b-instant` | `ollama:qwen3:4b` → `llama3:latest` → `mistral:7b` |

- Honors `Retry-After` headers with automatic per-model cooldowns.
- Exposes live routing telemetry at `GET /api/ai/status`.
- Works 100% deterministically with **zero API keys** when neither Groq nor Ollama is configured.

---

## Quick Start (Local Development)

### Prerequisites
- **Python 3.13+**
- **Node.js 20+**
- *(Optional)* **Ollama** (`qwen3:4b`, `llama3:latest`, `mistral:7b`) or a **Groq API key**

### 1. Start Backend (`http://127.0.0.1:8001`)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --port 8001
```

OpenAPI docs: `http://127.0.0.1:8001/docs`

### 2. Start Frontend (`http://127.0.0.1:5174`)

Open a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Visit `http://127.0.0.1:5174`.

### 3. Run Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

### 4. Export Static Snapshot (for Free CDN / HF Static Spaces)

```powershell
cd backend
.\.venv\Scripts\python.exe -m scripts.export_static
cd ..\frontend
$env:VITE_STATIC_MODE = "true"; npm run build
```

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for Docker, Hugging Face Static Space, and GitHub Actions cron setup.

---

## Project Structure

```text
fresher-radar-in/
├── .github/workflows/scrape.yml   # 11:00 AM & 11:00 PM IST scheduled scraper
├── backend/
│   ├── app/
│   │   ├── fetchers/              # 13+ ATS adapters, custom portals, JobSpy, Internshala, Unstop, generic URL
│   │   ├── services/              # filters, skills, enrich, dedup, ghost, matcher, ollama_ai router, scheduler, scraper
│   │   ├── db.py                  # SQLite schema & WAL persistence
│   │   ├── models.py              # Pydantic models & enums
│   │   └── main.py                # FastAPI server + SPA static serving
│   ├── data/                      # companies.yaml & seed snapshots
│   ├── scripts/export_static.py   # Static JSON snapshot exporter
│   └── tests/                     # Unit tests (intelligence & AI router failover)
├── frontend/
│   └── src/
│       ├── components/            # DiscoverView, ProfileView, TrackerView, ScraperView, InsightsView, JobDrawer
│       ├── services/              # api.ts, staticEngine.ts, browserResumeParser.ts, shareFormatter.ts
│       └── types/                 # Shared TypeScript interfaces
├── docs/
│   ├── ARCHITECTURE.md
│   ├── API.md
│   └── DEPLOYMENT.md
├── Dockerfile                     # Multi-stage production container (port 7860)
├── LICENSE                        # MIT License
└── THIRD_PARTY_NOTICES.md         # Third-party attributions
```

---

## Documentation

- [System Architecture](docs/ARCHITECTURE.md)
- [API Reference](docs/API.md)
- [Deployment & Scheduling Guide](docs/DEPLOYMENT.md)
- [Third-Party Notices](THIRD_PARTY_NOTICES.md)

## Security

- Never commit `.env` files, API keys, or access tokens.
- In Hugging Face Static Space mode, **no shared secrets are embedded**; optional Groq features use a strictly local browser-only BYOK key (`localStorage`).

## License

Released under the [MIT License](LICENSE) — © 2026 **Karnam Venkata Chaitanya**.
See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for upstream open-source attributions.
