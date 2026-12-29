<div align="center">

<img src="frontend/public/favicon.svg" alt="FresherRadar IN Logo" width="76" height="76" />

# FresherRadar IN

### Enterprise-Grade Early-Career Job Intelligence, Ghost-Job Detector & Privacy-First Career Matcher for India

[![Live App](https://img.shields.io/badge/Live_App-careers.chaitanya.qzz.io-2FD47A?style=for-the-badge&logo=googlechrome&logoColor=04140B)](https://careers.chaitanya.qzz.io/)
[![Portfolio](https://img.shields.io/badge/Portfolio-chaitanya.qzz.io-141414?style=for-the-badge&logo=vercel&logoColor=white)](https://chaitanya.qzz.io/)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-Connect-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/venkata-chaitanya-karnam-5849322ba/)
[![Hugging Face Space](https://img.shields.io/badge/HF_Space-Static_Mirror-FFD21E?style=for-the-badge&logo=huggingface&logoColor=141414)](https://venkatachaitanya-fresher.static.hf.space)

[![License: MIT](https://img.shields.io/badge/License-MIT-1A5D47?style=flat-square)](LICENSE)
[![Verified Boards](https://img.shields.io/badge/Verified_ATS_Boards-537-1A442F?style=flat-square)](backend/data/companies.yaml)
[![Active CI Sync](https://img.shields.io/badge/Auto_Sync-11_AM_%26_11_PM_IST-2DC68F?style=flat-square)](.github/workflows/scrape.yml)
[![Strict Filter](https://img.shields.io/badge/Experience_Gate-0%E2%80%932_Yrs_Only-0B3D2E?style=flat-square)](backend/app/services/filters.py)
[![Tests](https://img.shields.io/badge/Pytest-14_Passed-success?style=flat-square)](backend/tests/)
[![Stack](https://img.shields.io/badge/Stack-Python_3.13_%7C_FastAPI_%7C_React_18_%7C_TS-141414?style=flat-square)](#tech-stack)

**Aggregating Indian IT & Non-IT internships, fresher, graduate & apprentice roles from 537 live-verified official company ATS boards and 12 active platforms — strictly filtered to 0–2 years, deduplicated, trust-scored, and matched privately inside your browser.**

[**Launch Live App ↗**](https://careers.chaitanya.qzz.io/) · [**Submit a Career Page**](https://github.com/karnamvenkatachaitanya/fresher-radar-in/issues/new?labels=career-page-submission) · [**Architecture**](docs/ARCHITECTURE.md) · [**API Reference**](docs/API.md) · [**Deployment**](docs/DEPLOYMENT.md)

</div>

---

## Live Platform Snapshot

| Metric | Live Production Value |
| :--- | :--- |
| **Production URL** | [`https://careers.chaitanya.qzz.io/`](https://careers.chaitanya.qzz.io/) (HTTPS · Custom Domain · GitHub Pages) |
| **Verified Company ATS Boards** | **`537`** live-probed HTTP-200 boards (`backend/data/companies.yaml`) |
| **Active Job Engines / Platforms** | **`12`** live platforms (Unstop, Internshala, LinkedIn, Naukri, Indeed, Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Remotive & more) |
| **Strict Early-Career Guarantee** | **`0` senior / `3+ yr` leaks** — URL slugs, `Experience:` fields, and range regex enforced at ingestion & client render |
| **Refresh Cadence** | Automated every **12 hours** (`11:00 AM` & `11:00 PM IST`) via GitHub Actions |
| **Privacy Model** | **100% browser-only** profiles, resumes, trackers & optional BYOK API keys (`localStorage`) — zero user PII stored in any server database |
| **Community Expansion** | Automated **Career Page Verification Agent** validates, rejects non-career links, commits verified boards & triggers immediate scrapes |

---

## Why FresherRadar IN?

Indian freshers waste hours jumping across LinkedIn, Naukri, Unstop, Internshala, and hundreds of career portals — only to hit **6–11 year "fresher" listings**, **expired ghost postings**, **broken reposts**, and **mandatory sign-ups that harvest resumes**.

**FresherRadar IN** solves this as a single zero-login, privacy-first intelligence platform:

- **Direct-from-source verification:** Prioritizes official ATS apply links (`Greenhouse`, `Ashby`, `Lever`, `SmartRecruiters`, `Workable`, `Keka`, `Zoho Recruit`) whenever a role is reposted on aggregators.
- **Zero fake fit scores:** Fit percentages stay cleanly locked until *you* configure your own browser-local profile — no deceptive baseline numbers shown to first-time visitors.
- **True early-career signal:** Parses Naukri URL slugs (`-6-to-11-years-`), structured `experience_range` metadata, and standalone ranges (`3-6 yrs`, `4-8 years`) to keep senior and leadership roles out of fresher feeds.
- **Zero raw HTML dumps:** Safely unescapes double-encoded ATS feeds and renders clean headings, bold lead-ins, and bulleted lists with zero `dangerouslySetInnerHTML` XSS exposure.

---

## Core Capabilities

### 1. Multi-Source Discovery Engine (`537` Verified Boards)
| ATS Engine | Verified Boards | Coverage Highlights |
| :--- | :---: | :--- |
| **Greenhouse** | `206` | Databricks, Stripe, Rubrik, CloudSEK, Enterpret, Groww, Slice, Cloudflare, MongoDB, Anthropic, Scale AI, IMC Trading, Tower Research, Zenoti, Harness |
| **Ashby** | `197` | OpenAI, Perplexity, Notion, Sarvam AI, LangChain, Cohere, ElevenLabs, Supabase, Snowflake, SigNoz, Linear, Ramp, Replit, Modal |
| **Lever** | `49` | Paytm, Meesho, CRED, Palantir, Zeta, FamPay, Pocket FM, Porter, Mindtickle, Hevo Data, Netomi, HighLevel |
| **SmartRecruiters** | `49` | Bosch, Continental, Western Digital, Freshworks, NielsenIQ, Experian, Sutherland, Eurofins, Nagarro, Wabtec, Ubisoft, LinkedIn |
| **Workday** | `30` | Cataloged MNC boards (Nvidia, Salesforce, Adobe, Mastercard, Barclays, PayPal, Intel, BlackRock, Micron, HPE, Target, Airbus, GE Vernova, Marvell)* |
| **Workable / Keka / Zoho Recruit** | `6` | Richpanel, Enveu, Minfy, GeeksforGeeks, Quadeye & more |

*\*Workday boards remain cataloged in `backend/data/companies.yaml` outside the automated 12-hour CI cycle to respect upstream anti-bot challenges cleanly.*

Plus live adapters for **Unstop**, **Internshala (IT & Non-IT)**, **Instahyre**, **Remotive**, **RemoteOK**, and **JobSpy** (`LinkedIn`, `Indeed India`, `Naukri`, `Glassdoor India`, `Google Jobs`).

### 2. Automated Community Career Page Verification Agent
Anyone can submit a new company career page from the **`SOURCES`** tab. A dedicated GitHub Actions workflow ([`.github/workflows/verify-career-page.yml`](.github/workflows/verify-career-page.yml)) runs [`verify_submit_source.py`](backend/scripts/verify_submit_source.py) automatically:
1. **SSRF & safety guard:** Rejects non-HTTP(S) schemes, private/loopback/reserved IPs, and blocked non-career domains (YouTube, Instagram, docs, etc.).
2. **Duplicate check:** Compares against both `companies.yaml` and `community_sources.yaml`.
3. **Live verification:** Probes known ATS APIs or evaluates HTML for Schema.org `JobPosting`, job anchor links, ATS embeds, and career-page signals.
4. **Action:**
   - **Invalid / non-career / unreachable** → comments the exact reason, labels `rejected`, closes issue (**skipped**).
   - **Verified career page** → appends to [`backend/data/community_sources.yaml`](backend/data/community_sources.yaml), commits to `main`, dispatches `scrape.yml` immediately, labels `verified-added`, comments live count, and closes issue.

### 3. Privacy-First Browser Profile & Client-Side BYOK AI Router
- **Resume auto-fill (PDF, DOCX, TXT, MD):** Runs `pdfjs-dist` + `mammoth` directly inside the browser in static mode (`pypdf` + `python-docx` in local backend mode). Your resume **never leaves your device**.
- **Optional BYOK AI Keys:** Configure your own free API keys inside **Profile** (stored strictly in `localStorage`):
  - **Primary:** Groq (`gsk_...` — `llama-3.1-8b-instant` / `llama-3.3-70b-versatile`)
  - **Automatic Failover:** Google Gemini (`AIza...` — `gemini-2.0-flash`) with **90-second cooldown** on HTTP `429`
  - **Zero-Key Fallback:** Deterministic search filtering, resume parsing, and career coaching work out of the box with no keys at all.
- **One-click wipe:** Built-in **Clear My Browser Data** button removes profile, tracker, reports, custom list, and keys instantly.

### 4. Editorial Discovery UX & Dual-Track Intelligence
- **Instant Hero Search:** Proper `<form>` submission, debounced live filtering, word-boundary matching for short skills (`AI`, `ML`, `C`, `R`, `HR`), quick-search chips (`Python`, `Remote`, `Hybrid`, `Data Analyst`, `Marketing`, `Bengaluru`, `Internships`), removable filter pills, and automatic collapse of curated sections during active searches.
- **Curated Collections:** **High Pay Opportunities** (annualized INR CTC/stipend), **Best Roles Right Now**, **Top MNCs Hiring**, and **Top Startups & High-Growth** — plus **Today’s Five Strongest Matches** (`3 IT + 2 Non-IT`) unlocked strictly when a visitor sets their browser profile.
- **Clear Card Signals:** Every card displays **Domain (`IT`/`Non-IT`)**, **Role Tier**, **Work Mode (`Remote` / `Hybrid` / `Onsite`)**, **Location (`+N`)**, **INR Pay**, **Verified Experience Pill**, **Official Source**, **Posting Age**, and a full-width split **`[ Apply Direct ↗ | Share ]`** button (bold Unicode post ready for WhatsApp, Telegram & LinkedIn).
- **Two-Tier Ghost-Job Reality Signal:** Structural signals (`evergreen_posting`, `ats_absent` with corroboration gating) + outcome signals (`silent_applications`, `user_reports` with `CONTRIBUTOR_GATE = 2`). Structural evidence alone never flags a role as `likely` ghost.
- **Application Tracker & Analytics:** Local Kanban pipeline (`saved → applied → oa → interview → offer / rejected / ghosted`), Market Insights visualizations, and Telegram digest preview generator.

---

## System Architecture

```mermaid
flowchart TB
    subgraph Sources["537 Verified Sources & Live Job Boards"]
        A["Direct ATS APIs<br/>(Greenhouse · Ashby · Lever ·<br/>SmartRecruiters · Workable · Keka · Zoho)"]
        B["Job Boards<br/>(Unstop · Internshala · LinkedIn ·<br/>Indeed · Naukri · Instahyre · Remotive)"]
        C["Community Submissions<br/>(GitHub Issue · career-page-submission)"]
    end

    subgraph Agent["GitHub Actions Automation"]
        V["Verification Agent<br/>(SSRF · ATS Probe · JSON-LD Check)"]
        S["12h Scrape & Export Job<br/>(11:00 AM & 11:00 PM IST)"]
    end

    subgraph Core["Clean-Room Intelligence Pipeline"]
        F["India & Strict 0–2 Yr Gate<br/>(URL Slugs · Exp Range · Senior Block)"]
        E["Enricher & IT/Non-IT Classifier<br/>(Skills · Degrees · Batches · INR CTC)"]
        D["Canonical Deduplicator<br/>(Official ATS Link Wins)"]
        G["Two-Tier Ghost-Job Engine"]
        DB[("SQLite WAL DB")]
    end

    subgraph Delivery["Dual Deployment Modes"]
        GH["GitHub Pages<br/>careers.chaitanya.qzz.io"]
        HF["Hugging Face Static Space<br/>(Mirror Snapshot)"]
        LOC["Local Full-Stack Mode<br/>FastAPI + Groq/Ollama Router"]
        BR["Visitor Browser (100% Private)<br/>localStorage · PDF.js · BYOK AI Router"]
    end

    C --> V -->|"verified"| S
    A --> S
    B --> S
    S --> F --> E --> D --> G --> DB
    DB --> GH
    DB --> HF
    DB --> LOC
    GH <--> BR
    HF <--> BR
```

---

## Intelligent AI Routing

### Browser-Side BYOK Mode (Public Static Hosting)
| Tier | Primary | Automatic Failover (`429` / Error) | Zero-Key Fallback |
| :--- | :--- | :--- | :--- |
| **`fast`** (search parsing) | `groq:llama-3.1-8b-instant` | `gemini:gemini-2.0-flash` → `groq:llama-3.3-70b-versatile` | Smart keyword parser |
| **`smart`** (resume & coaching) | `groq:llama-3.3-70b-versatile` | `gemini:gemini-2.0-flash` → `groq:llama-3.1-8b-instant` | Deterministic parser & coach |

### Backend Mode (Local / Self-Hosted FastAPI)
| Task | Primary | Secondary | Local Failover (`429` / Timeout) |
| :--- | :--- | :--- | :--- |
| **`search_parse` / `jd_enrich`** | `groq:llama-3.1-8b-instant` | `groq:llama-3.3-70b-versatile` | `ollama:qwen3:4b` → `llama3:latest` → `mistral:7b` |
| **`resume_extract` / `job_advice`** | `groq:llama-3.3-70b-versatile` | `groq:llama-3.1-8b-instant` | `ollama:qwen3:4b` → `llama3:latest` → `mistral:7b` |

Live telemetry is exposed at `GET /api/ai/status` (honoring `Retry-After` cooldowns).

---

## Tech Stack

- **Backend:** Python `3.13`, FastAPI, Pydantic v2, SQLite (WAL mode), `httpx`, `beautifulsoup4`, `lxml`, `python-jobspy`, `pypdf`, `python-docx`, `PyYAML`, `APScheduler`
- **Frontend:** React `18`, TypeScript, Vite `6`, Tailwind CSS `3`, `lucide-react`, `recharts`, `pdfjs-dist`, `mammoth`
- **Automation & Hosting:** GitHub Actions (12h cron + Verification Agent), GitHub Pages (custom domain + HTTPS), Hugging Face Static Spaces, Docker

---

## Quick Start (Local Development)

### Prerequisites
- **Python 3.13+** and **Node.js 20+**
- *(Optional)* **Ollama** or a **Groq / Gemini API key**

### 1. Backend (`http://127.0.0.1:8001`)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --port 8001
```

Interactive OpenAPI docs: `http://127.0.0.1:8001/docs`

### 2. Frontend (`http://127.0.0.1:5174`)

```powershell
cd frontend
npm install
npm run dev
```

### 3. Tests & Static Production Build

```powershell
# Backend unit tests (filters, experience gate, ghost signals, AI failover, career-page verifier)
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Export static snapshot & build CDN bundle
.\.venv\Scripts\python.exe -m scripts.export_static
cd ..\frontend
$env:VITE_STATIC_MODE = "true"; npm run build
```

---

## Repository Layout

```text
fresher-radar-in/
├── .github/workflows/
│   ├── scrape.yml                 # 12h automated scrape & GitHub Pages deploy (11 AM / 11 PM IST)
│   └── verify-career-page.yml     # Automated Career Page Verification Agent for community issues
├── backend/
│   ├── app/
│   │   ├── fetchers/              # Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Workday, Keka, Zoho, Freshteam, Unstop, Internshala, JobSpy, generic URL verifier
│   │   ├── services/              # filters, enrich, skills, dedup, ghost, matcher, ollama_ai, scheduler, scraper, seed, telegram
│   │   ├── db.py                  # SQLite WAL schema & persistence
│   │   ├── models.py              # Pydantic models & enums
│   │   └── main.py                # FastAPI server & SPA hosting
│   ├── data/
│   │   ├── companies.yaml         # 537 live-verified official public ATS boards
│   │   └── community_sources.yaml # Agent-verified community submissions
│   ├── scripts/                   # ci_scrape_export.py, export_static.py, verify_submit_source.py
│   └── tests/                     # 14 unit tests (AI router, verifier agent, intelligence pipeline)
├── frontend/
│   ├── public/                    # CNAME, favicon.svg, static-data/*.json
│   └── src/
│       ├── components/            # DiscoverView, ProfileView, TrackerView, ScraperView, InsightsView, JobDrawer, RoleOverview, badges
│       ├── services/              # api.ts, staticEngine.ts, browserResumeParser.ts, shareFormatter.ts
│       └── types/                 # Shared TypeScript interfaces
├── docs/                          # ARCHITECTURE.md, API.md, DEPLOYMENT.md
├── Dockerfile                     # Production container (port 7860)
├── LICENSE                        # MIT License
└── THIRD_PARTY_NOTICES.md         # Open-source attributions
```

---

## Documentation & Security

- [System Architecture](docs/ARCHITECTURE.md) · [API Reference](docs/API.md) · [Deployment Guide](docs/DEPLOYMENT.md) · [Third-Party Notices](THIRD_PARTY_NOTICES.md)
- **Zero shared secrets** are ever committed or bundled into client JavaScript.
- Optional API keys stay strictly inside each visitor's own `localStorage`.
- The Career Page Verification Agent enforces SSRF blocking, private IP rejection, and blocked-host checks on every submitted URL.

---

## Author & Credits

<div align="center">

Built, architected, and maintained by **Karnam Venkata Chaitanya**  
*Forward Deployed Engineer · Edge AI, AI Agents & Secure Real-World Systems*

[![Portfolio](https://img.shields.io/badge/Portfolio-chaitanya.qzz.io-141414?style=for-the-badge&logo=vercel&logoColor=white)](https://chaitanya.qzz.io/)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-venkata--chaitanya--karnam-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/venkata-chaitanya-karnam-5849322ba/)
[![GitHub](https://img.shields.io/badge/GitHub-@karnamvenkatachaitanya-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/karnamvenkatachaitanya)

Live Project: **[https://careers.chaitanya.qzz.io/](https://careers.chaitanya.qzz.io/)**

If **FresherRadar IN** helped you land an interview or saved you hours of searching, consider giving the repo a ⭐ and sharing it with fellow students!

</div>

---

## License

Released under the [MIT License](LICENSE) — Copyright © 2026 **Karnam Venkata Chaitanya** ([chaitanya.qzz.io](https://chaitanya.qzz.io/)).  
See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for upstream open-source attributions.
