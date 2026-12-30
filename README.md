<div align="center">

<img src="frontend/public/favicon.svg" alt="FresherRadar IN Logo" width="76" height="76" />

# FresherRadar IN

### Enterprise-Grade Early-Career Job Intelligence & Privacy-First Career Matcher for India

[![Live Demo](https://img.shields.io/badge/🌐_Live_App-careers.chaitanya.qzz.io-2FD47A?style=for-the-badge)](https://careers.chaitanya.qzz.io/)
[![Portfolio](https://img.shields.io/badge/Portfolio-chaitanya.qzz.io-141414?style=for-the-badge)](https://chaitanya.qzz.io/)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-Connect-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/venkata-chaitanya-karnam-5849322ba/)

[![Verified Career Portals](https://img.shields.io/badge/Verified_Career_Portals-720-1A442F?style=flat-square)](backend/data/companies.yaml)
[![Active Platforms](https://img.shields.io/badge/Active_Platforms-13-1A5D47?style=flat-square)](https://careers.chaitanya.qzz.io/)
[![Strict Experience Gate](https://img.shields.io/badge/Experience_Gate-0%E2%80%932_Yrs_Only-0B3D2E?style=flat-square)](backend/app/services/filters.py)
[![Auto Sync](https://img.shields.io/badge/GitHub_Actions-11_AM_%26_11_PM_IST-2DC68F?style=flat-square)](.github/workflows/scrape.yml)
[![Python 3.13](https://img.shields.io/badge/FastAPI-Python_3.13-009688?style=flat-square&logo=fastapi)](https://fastapi.tiangolo.com)
[![React 18](https://img.shields.io/badge/React_18-TypeScript_+_Vite-141414?style=flat-square&logo=react&logoColor=61DAFB)](https://react.dev)
[![Tests](https://img.shields.io/badge/Pytest-14_Passed-success?style=flat-square)](backend/tests/)
[![License: MIT](https://img.shields.io/badge/License-MIT-1A5D47?style=flat-square)](LICENSE)

---

**Aggregating Indian IT & Non-IT internships, fresher, graduate, and apprentice roles from 720 live-verified official career portals (549 direct ATS boards + 171 verified HTML/JSON-LD pages) and 13 active platforms — strictly filtered to 0–2 years, deduplicated, trust-scored, and matched 100% privately inside the visitor's own browser.**

**IT Track** · **Non-IT Track** · **Zero Login** · **100% Browser-Private Profiles**

</div>

---

## 📸 Application Showcase

Live screenshots captured directly from **[https://careers.chaitanya.qzz.io/](https://careers.chaitanya.qzz.io/)** with zero saved user profile.

<table>
<tr>
<td width="50%"><img src="docs/screenshots/01-hero-discover.png" alt="Discover Hero and Privacy Banner" /><br/><b>Privacy-first discovery hero</b> — Instant search composer, update-profile banner, and <code>CURATED COLLECTIONS</code> leading the page</td>
<td width="50%"><img src="docs/screenshots/02-high-pay-cards.png" alt="High Pay Opportunities Cards" /><br/><b>Early-career High Pay cards</b> — Clear <code>Experience</code>, <code>Work Mode</code>, <code>Source</code>, <code>INR Pay</code>, no fake <code>% FIT</code>, and full-width split <code>Apply Direct ↗ | Share</code></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/06-search-results.png" alt="Instant Python Search Results" /><br/><b>Instant search &amp; active filters</b> — Searching <code>python</code> hides curated rows and renders results immediately with removable filter chips</td>
<td width="50%"><img src="docs/screenshots/03-role-overview.png" alt="Clean Formatted Role Overview" /><br/><b>Clean XSS-safe Role Overview</b> — Double-escaped ATS HTML (Databricks) rendered into crisp headings, bold lead-ins, and bullet lists</td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/08-experience-drawer.png" alt="Job Drawer with Experience and Fit Score Locked" /><br/><b>Honest experience &amp; fit lock</b> — Dedicated <code>Experience</code> tile, <code>Hybrid</code> badge, <code>AI Career Coach</code>, and <code>Personalized Fit Score Locked</code> until profile is set</td>
<td width="50%"><img src="docs/screenshots/04-fit-locked-drawer.png" alt="Remote Job Drawer with Ghost-Job Reality Signal" /><br/><b>Ghost-Job Reality Signal</b> — Two-tier trust scoring (<code>100/100</code>), <code>Remote</code> badge, community report flag, and direct source link</td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/05-sources-agent.png" alt="Sources Directory and Career Page Verification Agent" /><br/><b>Add a Career Page (Agent Auto-Verified)</b> — Users submit any career URL; our GitHub Actions agent verifies real job boards and skips spam/non-career links</td>
<td width="50%"><img src="docs/screenshots/07-profile-byok.png" alt="Profile BYOK AI Key Setup and Guide" /><br/><b>Browser-only BYOK AI router</b> — Optional Groq + Gemini keys stored strictly in <code>localStorage</code> with automatic <code>429</code> failover and a 2-minute free key guide</td>
</tr>
</table>

---

## 📑 Table of Contents

| Section | Description |
|---|---|
| [The Problem We Solve](#-the-problem-we-solve) | Why Indian freshers struggle across fragmented job boards |
| [System Architecture](#-system-architecture) | End-to-end ingestion, verification & client architecture |
| [Deployment Architecture](#-deployment-architecture) | GitHub Actions, GitHub Pages, HF Mirror & Local mode |
| [AI Intelligence Layer](#-ai-intelligence-layer) | Browser-side BYOK + local Ollama/Groq routing matrix |
| [Core Features](#-core-features) | Key engineering & UX capabilities |
| [Data Model & Privacy](#-data-model--privacy) | SQLite WAL schema & zero-PII browser storage |
| [Local Setup](#-local-setup) | Run full-stack or static build in 5 minutes |
| [Live Demo Script](#-live-demo-script) | 5-minute walkthrough for reviewers & recruiters |
| [Data Quality & Safety Shield](#-data-quality--safety-shield) | Six deterministic guardrails before anything renders |
| [Platform Capabilities & Evidence](#-platform-capabilities--evidence) | Point-by-point feature map & test verification |
| [Author & Credits](#-author--credits) | Creator links, portfolio, LinkedIn & license |

---

## 🌍 The Problem We Solve

### The Indian Early-Career Hiring Reality

Students and graduates apply across **LinkedIn, Naukri, Unstop, Internshala, Indeed, and hundreds of separate ATS portals** — losing hours to misleading "fresher" posts that secretly demand **6–11 years**, dead reposts, raw HTML descriptions, and platforms requiring resumes just to browse.

```mermaid
flowchart LR
    subgraph Before["❌ Broken Job Search"]
        direction TB
        P1["📄 20+ fragmented job boards"]
        P2["⏳ 6–11 yr roles tagged 'fresher'"]
        P3["👻 Stale reposts & ghost listings"]
        P4["🧩 Raw HTML & broken descriptions"]
        P5["📊 Fake % fit scores with no profile"]
        P6["🔒 Resumes uploaded to unknown DBs"]
    end

    subgraph After["✅ FresherRadar IN"]
        direction TB
        S1["⚡ 537 live-verified ATS boards"]
        S2["🛑 Strict 0–2 yr gate (0 senior leaks)"]
        S3["🛡️ Two-tier Ghost-Job Reality Signal"]
        S4["✨ Clean XSS-safe Role Overview"]
        S5["🎯 Honest locked scores until set"]
        S6["🔐 100% browser-only profile & keys"]
    end

    Before -- "Intelligence Pipeline" --> After
```

### Three Critical Bottlenecks We Fixed

| Bottleneck | The Problem | Our Engineering Solution |
|---|---|---|
| **Hidden Experience Traps** | Aggregators like Naukri hide experience inside URL slugs (`-6-to-11-years-`) or return empty descriptions while tagging jobs as early-career. | Parses URL slugs, `experience_range` metadata, and standalone ranges (`3-6 yrs`, `4-8 years`), enforcing a strict **0–2 yr gate** at both ingestion and render (**`0` `3+ yr` leaks** verified live). |
| **Deceptive Scoring & Clutter** | Job portals show meaningless baseline fit percentages or bury freshers under senior `Head of Engineering` / `Distinguished Engineer` cards. | Fit scores stay **locked** until a visitor configures their own browser profile. Curated collections strictly exclude senior/leader/3+ yr titles. |
| **Privacy & Trust Erosion** | Uploading resumes and API keys to public third-party databases risks exposing sensitive student PII and credentials. | Profiles, PDF/DOCX parsing (`pdfjs-dist` + `mammoth`), application trackers, and optional BYOK AI keys stay **100% inside the visitor's own browser (`localStorage`)** — zero PII ever stored on our servers. |

---

## 🏛 System Architecture

The platform separates **automated public scraping & verification** from **100% private client-side personalization**:

```mermaid
flowchart TB
    subgraph Sources["🌍 Source Layer — 537 Verified Boards + Live Job Boards"]
        direction TB
        ATS["Direct Official ATS APIs<br/>• Greenhouse (206) · Ashby (197)<br/>• Lever (49) · SmartRecruiters (49)<br/>• Workable · Keka · Zoho Recruit<br/>• Workday (30 cataloged)"]
        Boards["Indian & Global Job Boards<br/>• Unstop · Internshala (IT & Non-IT)<br/>• LinkedIn · Indeed · Naukri<br/>• Instahyre · Remotive · RemoteOK"]
        Community["Community Submissions<br/>GitHub Issue<br/><code>career-page-submission</code>"]
    end

    subgraph Automation["⚙️ Automation & Verification Layer — GitHub Actions"]
        direction TB
        Agent["Career Page Verification Agent<br/>• SSRF & Private-IP Guard<br/>• Blocked Non-Career Host Check<br/>• ATS API Probe & JSON-LD Check<br/>• Auto-Reject / Auto-Merge + Dispatch"]
        Cron["12-Hour Scraper Orchestrator<br/>11:00 AM & 11:00 PM IST Daily<br/>• Semaphore(16) Async Fetcher<br/>• Safety Threshold Export Guard"]
    end

    subgraph Core["🧠 Clean-Room Intelligence Pipeline — Python 3.13"]
        direction TB
        Filter["India & Strict 0–2 Yr Gate<br/>• URL Slug Parser (-6-to-11-years-)<br/>• Seniority & Leader Blocker"]
        Enrich["Enricher & IT/Non-IT Classifier<br/>• 65+ Skills · Degrees · Batches<br/>• INR LPA / Stipend Annualizer<br/>• Double-Escaped HTML Cleaner"]
        Dedup["Canonical Deduplicator<br/>Official Direct ATS Link Wins"]
        Ghost["Two-Tier Ghost-Job Engine<br/>Structural + Outcome Evidence"]
        DB[("SQLite WAL Database<br/>Public Listings Only · Zero PII")]
    end

    subgraph Delivery["🖥️ Presentation Tier — React 18 + TypeScript + Vite"]
        direction TB
        UI["Nirvaha × Studlyf Editorial UI<br/>• Instant Search & Curated Collections<br/>• XSS-Safe Role Overview Renderer<br/>• Split Apply Direct ↗ | Share CTA"]
        Client["100% Private Browser Engine<br/>• localStorage Profile, Tracker & Keys<br/>• PDF.js + Mammoth Resume Auto-Fill<br/>• Client-Side BYOK AI Router (429 Failover)"]
    end

    Community --> Agent
    Agent -- "Verified YAML Commit + Dispatch" --> Cron
    ATS --> Cron
    Boards --> Cron
    Cron --> Filter --> Enrich --> Dedup --> Ghost --> DB
    DB -- "static-data/*.json" --> UI
    UI <--> Client
```

---

## 🚀 Deployment Architecture

Built for **zero-cost, high-reliability, always-on public hosting** with full local self-host capability:

```mermaid
flowchart LR
    subgraph CI["🔄 GitHub Actions CI/CD"]
        Scrape["scrape.yml<br/>Cron: 11:00 AM & 11:00 PM IST<br/>• Python 3.13 Scraper<br/>• Node 22 Vite Static Build"]
        Verify["verify-career-page.yml<br/>Event: Issue Labeled<br/>• Auto-Verify & Update YAML"]
    end

    subgraph Prod["🌍 Production Delivery"]
        Pages["GitHub Pages (Primary)<br/>careers.chaitanya.qzz.io<br/>• Custom Domain + HTTPS<br/>• Global CDN Edge"]
        HF["Hugging Face Static Space<br/>Mirror Snapshot<br/>• venkatachaitanya-fresher.static.hf.space"]
    end

    subgraph Local["💻 Optional Self-Hosted / Local Mode"]
        FastAPI["FastAPI Backend (:8001)<br/>• Live On-Demand Scraping<br/>• Groq ↔ Local Ollama AI Router"]
    end

    subgraph User["🔐 Visitor Browser"]
        Browser["Zero-Login SPA<br/>• Profile & Resume in localStorage<br/>• Direct HTTPS BYOK AI Calls"]
    end

    Verify --> Scrape
    Scrape -- "Deploy Artifact" --> Pages
    Scrape -. "Optional Sync" .-> HF
    Pages <--> Browser
    HF <--> Browser
    FastAPI <-. "Dev / Self-Host" .-> Browser
```

| Layer | Platform | Key Capabilities |
|---|---|---|
| **Primary Hosting** | GitHub Pages (`careers.chaitanya.qzz.io`) | Custom subdomain, HTTPS, CDN edge, zero sleep mode |
| **Mirror Space** | Hugging Face Static Spaces | Free static snapshot mirror |
| **12h Scraper & Agent** | GitHub Actions | `ubuntu-latest`, Python 3.13, `35m` timeout, automated `community_sources.yaml` PR/commit |
| **Local Full-Stack** | FastAPI + Uvicorn + SQLite WAL | On-demand scraping, Telegram digests, Groq ↔ Ollama intelligent routing |

> 📖 **Full guide**: See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for custom domain DNS, Docker, and scheduled automation setup.

---

## 🧠 AI Intelligence Layer

FresherRadar IN supports **two independent AI routing modes** — both with automatic rate-limit failover and **zero-key deterministic fallback**:

```mermaid
flowchart LR
    Task["⚡ User Action<br/>(Search / Resume / Coach)"] --> Check{"BYOK Key<br/>Configured?"}
    Check -- "Yes (Browser)" --> Groq["🚀 Primary: Groq Cloud<br/>llama-3.1-8b / 3.3-70b"]
    Groq -- "HTTP 429 (90s cooldown)" --> Gemini["🔄 Failover: Gemini<br/>gemini-2.0-flash"]
    Gemini -- "Unavailable" --> Det["📐 Deterministic Engine<br/>Always Works Offline"]
    Check -- "No" --> Det
```

### Model Routing Matrix

| Mode | Task | Primary | Automatic Failover (`429` / Error) | Zero-Key Fallback |
|---|---|---|---|---|
| **Browser BYOK** | `fast` (search filter) | `groq:llama-3.1-8b-instant` | `gemini:gemini-2.0-flash` → `groq:llama-3.3-70b-versatile` | Smart word-boundary keyword parser |
| **Browser BYOK** | `smart` (resume & coach) | `groq:llama-3.3-70b-versatile` | `gemini:gemini-2.0-flash` → `groq:llama-3.1-8b-instant` | PDF.js/Mammoth + deterministic coach |
| **Backend FastAPI** | `search_parse` / `jd_enrich` | `groq:llama-3.1-8b-instant` | `groq:llama-3.3-70b-versatile` → `ollama:qwen3:4b` → `llama3` → `mistral:7b` | Deterministic enricher |
| **Backend FastAPI** | `resume_extract` / `job_advice` | `groq:llama-3.3-70b-versatile` | `groq:llama-3.1-8b-instant` → `ollama:qwen3:4b` → `llama3` → `mistral:7b` | Deterministic matcher |

---

## ✨ Core Features

### 1. 537 Live-Verified Official ATS Career Boards
Every board in [`backend/data/companies.yaml`](backend/data/companies.yaml) passed a live **HTTP-200** probe with active open roles before inclusion (`1,217+` unique companies probed across 5 public ATS engines):
- **Greenhouse (`206`)** — Databricks, Stripe, Rubrik, CloudSEK, Enterpret, Groww, Slice, Cloudflare, MongoDB, Anthropic, Scale AI, IMC Trading, Tower Research, Zenoti, Harness
- **Ashby (`197`)** — OpenAI, Perplexity, Notion, Sarvam AI, LangChain, Cohere, ElevenLabs, Supabase, Snowflake, SigNoz, Linear, Ramp, Replit, Modal
- **Lever (`49`)** — Paytm, Meesho, CRED, Palantir, Zeta, FamPay, Pocket FM, Porter, Mindtickle, Hevo Data, Netomi, HighLevel
- **SmartRecruiters (`49`)** — Bosch, Continental, Western Digital, Freshworks, NielsenIQ, Experian, Sutherland, Eurofins, Nagarro, Wabtec, Ubisoft, LinkedIn
- **Workday (`30` cataloged)** — Nvidia, Salesforce, Adobe, Mastercard, Barclays, PayPal, Intel, BlackRock, Micron, HPE, Target, Airbus, GE Vernova, Marvell *(kept outside automated CI to respect upstream anti-bot challenges)*
- **Workable / Keka / Zoho Recruit (`6`)** — Richpanel, Enveu, Minfy, GeeksforGeeks, Quadeye

Plus **Unstop**, **Internshala (IT & Non-IT)**, **Instahyre**, **Remotive**, **RemoteOK**, and **JobSpy** (`LinkedIn`, `Indeed India`, `Naukri`, `Glassdoor India`, `Google Jobs`).

### 2. Strict `0–2 Year` Early-Career Gate (`0` Leaks Verified)
Extracts experience from URL slugs (Naukri `-6-to-11-years-`), structured `experience_range` metadata, `Experience:` fields, and text ranges while guarding against false positives like `"founded 10 years ago"`. Rejects `3+ yr` and senior/leader roles across **all** ingestion paths and in the client view.

### 3. Automated Community Career Page Verification Agent
Users submit any company career URL inside **`SOURCES`**. Our GitHub Actions agent ([`.github/workflows/verify-career-page.yml`](.github/workflows/verify-career-page.yml)) validates safety (SSRF/private IPs/blocked social sites), checks duplicates, probes ATS APIs or HTML/JSON-LD `JobPosting` signals — **skipping non-career links** and **auto-adding + scraping verified career pages** into [`community_sources.yaml`](backend/data/community_sources.yaml).

### 4. Dual-Track IT & Non-IT Curated Discovery
- **Today’s Five Strongest Matches** (`3 IT + 2 Non-IT` obsidian spotlight tiles) — unlocked only when a visitor sets their browser profile.
- **High Pay Opportunities** (annualized INR CTC/stipend), **Best Roles Right Now**, **Top MNCs Hiring**, and **Top Startups & High-Growth**.

### 5. XSS-Safe Structured Role Overview
Fixes double-escaped ATS HTML (like Greenhouse `&lt;p&gt;...&amp;nbsp;`) with a pure `DOMParser` → React renderer ([`RoleOverview.tsx`](frontend/src/components/RoleOverview.tsx)) — crisp headings, bold lead-ins, and bullet lists with **zero `dangerouslySetInnerHTML`**.

### 6. Instant Search & Multi-Signal Cards
- Proper `<form>` submit, cancels stale debounce, collapses curated sections immediately on active search, word-boundary matching for short skills (`AI`, `ML`, `C`, `R`, `HR`), quick-search chips, and removable active filter pills.
- Cards display **Domain**, **Role Tier**, **Work Mode (`Remote` / `Hybrid` / `Onsite`)**, clean **`+N` location**, **INR Pay**, **Experience pill**, **Official Source**, **Posting Age**, and balanced full-width **`[ Apply Direct ↗ | Share ]`** buttons.

### 7. One-Click Formatted Job Sharing
Splits every Apply button into **`Apply Direct ↗`** and **`Share`**, copying a bold Unicode summary formatted for WhatsApp, Telegram, and LinkedIn (plus native Web Share on mobile).

### 8. Browser-Only Resume Auto-Fill, Tracker & Analytics
Upload PDF/DOCX/TXT/MD resumes directly in the browser (`pdfjs-dist` + `mammoth`), manage applications in a local Kanban board (`saved → applied → oa → interview → offer / rejected / ghosted`), inspect Market Insights charts, and preview Telegram alert digests — all with a one-click **Clear My Browser Data** wipe.

---

## 🗄 Data Model & Privacy

Public job listings live in SQLite (WAL mode) with **zero user accounts and zero stored PII**:

```mermaid
erDiagram
    COMPANIES ||--o{ JOBS : "publishes (1:N)"
    COMPANIES ||--|| HEALTH : "tracks status"
    CUSTOM_SOURCES ||--o{ JOBS : "verified community"
    JOBS ||--o{ APPLICATIONS : "tracked locally"
    JOBS ||--o{ GHOST_REPORTS : "outcome signal"

    COMPANIES {
        string slug PK
        string name
        string tag
        string ats
        string careers_url
        int enabled
    }
    JOBS {
        string id PK
        string fingerprint
        string company
        string title
        string domain
        string role_type
        string work_mode
        int experience_min
        int experience_max
        string source
        int is_direct_ats
    }
    CUSTOM_SOURCES {
        int id PK
        string name
        string url UK
        string domain
        string detected_ats
    }
    HEALTH {
        string company_slug PK
        string status
        int last_count
        string last_success
    }
    APPLICATIONS {
        string job_id PK
        string stage
        string notes
    }
    GHOST_REPORTS {
        string job_id FK
        string reporter_id
        string reason
    }
```

**Privacy Guarantees (Static Production Mode):**
- **Zero backend PII storage:** Resumes, skills, degree, batch, tracker stages, and BYOK API keys never touch any server database.
- **Direct browser-to-provider AI calls:** Optional Groq (`gsk_...`) and Gemini (`AIza...`) keys are sent directly from the visitor's browser over HTTPS.
- **One-click wipe:** **Clear My Browser Data** in `PROFILE` deletes every `localStorage` entry immediately.

---

## 💻 Local Setup

### Prerequisites

| Requirement | Version |
|---|---|
| Python | 3.13+ |
| Node.js | 20+ |
| *(Optional)* Ollama / Groq / Gemini Key | Free tier supported |

### 1. Backend (`http://127.0.0.1:8001`)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --port 8001
```

OpenAPI docs: `http://127.0.0.1:8001/docs`

### 2. Frontend (`http://127.0.0.1:5174`)

```powershell
cd frontend
npm install
npm run dev
```

### 3. Tests & Static Export

```powershell
# Run all 14 backend unit tests
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Export static JSON snapshot & build production bundle
.\.venv\Scripts\python.exe -m scripts.export_static
cd ..\frontend
$env:VITE_STATIC_MODE = "true"; npm run build
```

---

## 🎬 Live Demo Script

> **Duration**: 3–5 minutes · **Live URL**: [https://careers.chaitanya.qzz.io/](https://careers.chaitanya.qzz.io/)

| Step | Action | What to Highlight |
|---|---|---|
| **1. First-Time Visitor** | Open [`careers.chaitanya.qzz.io`](https://careers.chaitanya.qzz.io/) in Incognito. | `CURATED COLLECTIONS` leads cleanly; **no fake `% FIT`**; Top 5 personalized picks stay locked until profile is set. |
| **2. High Pay Quality** | Inspect the 4 **High Pay Opportunities** cards. | Only genuine `0–2 yr` roles — clear **Experience**, **Work Mode**, **Source**, **Pay**, and balanced **`Apply Direct ↗ | Share`**. |
| **3. Instant Search** | Type `python` and press Enter (or click **Remote** chip). | Curated rows collapse immediately; exact match count + removable filter chips render right below the hero. |
| **4. Clean Role Overview** | Search `Databricks` → open **Forward Deployed Engineer (FDE)**. | Crisp headings, bold lead-ins, and bulleted lists with zero raw HTML tags or requisition junk. |
| **5. Browser-Only Profile** | Open **PROFILE** → expand the 2-minute free key guide. | High-security privacy guarantee banner, PDF/DOCX in-browser upload, optional Groq + Gemini BYOK routing. |
| **6. Verification Agent** | Open **SOURCES** → try `youtube.com/watch?v=abc` then `boards.greenhouse.io/razorpay`. | Non-career links rejected inline; real career boards save locally and link to auto-verified GitHub Issue submission. |
| **7. One-Click Share** | Click **`Share`** on any card. | Copies a crisp bold Unicode post ready for WhatsApp, Telegram, or LinkedIn. |

---

## 🛡 Data Quality & Safety Shield

Six deterministic layers protect every listing before it reaches a student:

```mermaid
flowchart TD
    Input["Incoming Posting / Submitted URL"] --> L1

    subgraph Shield["🛡️ Six-Layer Quality & Trust Shield"]
        L1["Layer 1: SSRF & Host Guard<br/><i>Blocks private IPs & non-career sites</i>"]
        L2["Layer 2: India & Strict 0–2 Yr Gate<br/><i>Rejects 3+ yr, URL slugs & senior/leader titles</i>"]
        L3["Layer 3: Canonical Deduplication<br/><i>Official ATS apply link always wins</i>"]
        L4["Layer 4: Two-Tier Ghost-Job Signal<br/><i>Structural + Outcome (CONTRIBUTOR_GATE = 2)</i>"]
        L5["Layer 5: XSS-Safe Role Overview<br/><i>DOMParser → React nodes (no raw HTML)</i>"]
        L6["Layer 6: Browser-Only Privacy<br/><i>Zero server DB storage of user PII or keys</i>"]
    end

    L1 --> L2 --> L3 --> L4 --> L5 --> L6 --> Safe["✅ Verified Early-Career Listing"]
```

---

## 📊 Platform Capabilities & Evidence

| Check / Verification | Live Result | Source / Command |
|---|---|---|
| **Verified Public ATS Boards** | **`537`** HTTP-200 boards (`0` dead 404s) | [`backend/data/companies.yaml`](backend/data/companies.yaml) |
| **Strict `3+ Yr` Leak Audit** | **`0` leaks** across `926` live roles | Live audit of `/static-data/jobs.json` |
| **Backend Test Suite** | **`14 passed`** (filters, exp gate, dedup, ghost, AI router, verifier agent) | `cd backend && pytest -v` |
| **Frontend Static & Default Builds** | **`tsc -b && vite build`** clean (0 errors) | `cd frontend && npm run build` |
| **Scheduled CI Reliability** | **`0` errors**, ~`4m` full 537-board scrape & deploy | [`.github/workflows/scrape.yml`](.github/workflows/scrape.yml) |
| **Live Browser QA** | **0 console errors** across Discover, Search, Drawer, Profile & Sources | Verified on `https://careers.chaitanya.qzz.io/` |

---

## 📚 Documentation

| Document | Description |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Clean-room scraper, deduplication, ghost-job engine & dual-mode SPA architecture |
| [docs/API.md](docs/API.md) | Full FastAPI REST endpoint reference |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | GitHub Pages custom domain, Docker, HF Static Mirror & scheduler guide |
| [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) | Upstream MIT & open-source library attributions |

---

## 👨‍💻 Author & Credits

<div align="center">

Built, architected, and maintained by **Karnam Venkata Chaitanya**  
*Forward Deployed Engineer · Edge AI, AI Agents & Secure Real-World Systems*

[![Portfolio](https://img.shields.io/badge/Portfolio-chaitanya.qzz.io-141414?style=for-the-badge)](https://chaitanya.qzz.io/)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-venkata--chaitanya--karnam-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/venkata-chaitanya-karnam-5849322ba/)
[![GitHub](https://img.shields.io/badge/GitHub-@karnamvenkatachaitanya-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/karnamvenkatachaitanya)

**Live App:** [https://careers.chaitanya.qzz.io/](https://careers.chaitanya.qzz.io/) · **Portfolio:** [https://chaitanya.qzz.io/](https://chaitanya.qzz.io/)

*If **FresherRadar IN** helped you or your friends land an interview, star the repo ⭐ and share it with fellow Indian students!*

Released under the [MIT License](LICENSE) — © 2026 **Karnam Venkata Chaitanya**

</div>
