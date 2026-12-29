# API Reference — FresherRadar IN

Base URL (local): `http://127.0.0.1:8001`  
Interactive OpenAPI docs: `http://127.0.0.1:8001/docs`

---

## Health & Discovery

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service health, open job counts (`IT`/`Non-IT`), source counts, active scrape & scheduler state |
| `GET` | `/api/recommendations` | Always returns Top 5 Picks: **3 diverse IT + 2 diverse Non-IT** |
| `GET` | `/api/jobs` | Faceted search, filter, match scoring & sorting |
| `GET` | `/api/jobs/{job_id}` | Full job details, match breakdown, ghost signal evidence & application history |
| `POST` | `/api/jobs/{job_id}/report-ghost` | Record a distinct-contributor ghost report |
| `GET` | `/api/facets` | Dynamic counts for categories, roles, sources, batches, cities & skills |
| `GET` | `/api/analytics` | Market insights: top skills, city trends, role tiers, sectors & trust metrics |

### `GET /api/jobs` Query Parameters
- `q` — multi-token keyword search
- `domain` — `IT` \| `Non-IT`
- `role_type` — `internship` \| `fresher` \| `graduate` \| `undergrad` \| `apprentice` \| `off_campus`
- `category` — `swe`, `data_ml`, `quant`, `hardware`, `security`, `cloud_devops`, `product`, `core`, `finance`, `hr`, `marketing`, `business`
- `location` — Indian city or `Remote`
- `batch` — integer year (`2025`–`2030`)
- `source` — `unstop`, `internshala`, `linkedin`, `indeed`, `naukri`, `glassdoor`, `instahyre`, `greenhouse`, `lever`, `workday`, etc.
- `ghost_filter` — `clean` \| `warned`
- `sort` — `fit` \| `newest` \| `salary` \| `trust`
- `limit` (1–200), `offset` (≥ 0)

---

## Profile & Resume Auto-Fill

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/profile` | Retrieve saved student profile |
| `PUT` | `/api/profile` | Update profile and immediately re-score all jobs |
| `POST` | `/api/profile/parse-resume` | Extract details from raw resume text |
| `POST` | `/api/profile/upload-resume` | Upload `.pdf`, `.docx`, `.txt`, or `.md` (`multipart/form-data`), extract & auto-save profile |

---

## Application Tracker (Kanban)

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/applications` | List tracked applications with silence detection (`≥ 21d`) |
| `POST` | `/api/applications/{job_id}` | Add or update application stage (`saved`, `applied`, `oa`, `interview`, `offer`, `rejected`, `ghosted`) & notes |
| `DELETE` | `/api/applications/{job_id}` | Remove job from tracker |

---

## Scrapers, Custom Career Pages & Scheduler

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/companies` | List built-in MNC & startup career pages with health stats |
| `GET` | `/api/custom-sources` | List user-added custom career pages |
| `POST` | `/api/custom-sources` | Add a custom career page URL (auto-detects ATS provider) |
| `POST` | `/api/custom-sources/{id}/scrape` | Scrape one custom career page immediately |
| `DELETE` | `/api/custom-sources/{id}` | Remove a custom career page |
| `GET` | `/api/scrape/status` | Live status of running scrape job |
| `GET` | `/api/scrape/runs` | Recent scrape runs and console logs |
| `POST` | `/api/scrape/run` | Trigger scrape (`internshala`, `jobspy_all`, `linkedin`, `indeed`, `naukri`, `glassdoor`, `startups`, `unstop`, `fast_ats`, `custom`, `heavy_ats`, `all`) |
| `GET` | `/api/scheduler/status` | 11 AM / 11 PM IST scheduler state & next run |
| `POST` | `/api/scheduler/toggle` | Pause or resume automated 12-hour runs |
| `POST` | `/api/scheduler/run-now` | Trigger full scheduled cycle immediately |

---

## AI Router (Groq ↔ Ollama) & Alerts

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/ai/status` | Active providers, task routes, cooldowns, hit counts & failovers |
| `POST` | `/api/ai/search` | Natural-language query → structured job filters |
| `POST` | `/api/ai/advise/{job_id}` | Tailored verdict, strengths, gaps, resume bullets & interview questions |
| `POST` | `/api/ai/enrich/{job_id}` | Deep JD extraction (summary, skills, batches, stipend, red flags) |
| `POST` | `/api/alerts/telegram` | Preview or send formatted Telegram digest |
