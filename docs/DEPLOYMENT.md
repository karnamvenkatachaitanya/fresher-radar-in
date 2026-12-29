# Deployment & Scheduling Guide

## 1. Local Full-Stack Deployment

```powershell
# Backend (port 8001)
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --host 127.0.0.1 --port 8001

# Frontend (port 5174)
cd frontend
npm install
npm run dev
```

### Optional Environment Variables (`backend/.env`)
- `GROQ_API_KEY` — enables ultra-fast Groq primary routing (automatically fails over to local Ollama on `429` or outage).
- `GROQ_MODEL` — defaults to `llama-3.3-70b-versatile`.
- `GROQ_FAST_MODEL` — defaults to `llama-3.1-8b-instant`.
- `OLLAMA_BASE_URL` — defaults to `http://127.0.0.1:11434`.
- `TELEGRAM_BOT_TOKEN` & `TELEGRAM_CHAT_ID` — enables live Telegram alert digests.

---

## 2. Docker Single-Container Deployment

Build and run the multi-stage container serving both `/api/*` and the compiled React SPA on port `7860`:

```bash
docker build -t fresher-radar-in .
docker run -p 7860:7860 -e GROQ_API_KEY=your_key_here fresher-radar-in
```

Compatible with any Docker host (Render, Koyeb, Railway, Fly.io, VPS, or Hugging Face PRO Docker Spaces).

---

## 3. GitHub Pages + Custom Subdomain (`careers.chaitanya.qzz.io`)

This repository is pre-configured for **free GitHub Pages hosting** with automatic **11:00 AM & 11:00 PM IST** refreshes via [.github/workflows/scrape.yml](../.github/workflows/scrape.yml) and [CNAME](../frontend/public/CNAME).

### Step 1 — DNS Record (at your `chaitanya.qzz.io` DNS provider)
Add this DNS record:

| Type | Name / Host | Target / Value | Proxy / TTL |
| :--- | :--- | :--- | :--- |
| `CNAME` | `careers` | `karnamvenkatachaitanya.github.io` | DNS only (gray cloud if Cloudflare) / Auto |

### Step 2 — GitHub Repository Settings
1. Open **Settings → Pages**.
2. Under **Build and deployment → Source**, choose **GitHub Actions**.
3. Under **Custom domain**, enter `careers.chaitanya.qzz.io` (auto-detected from `dist/CNAME` after first workflow run).
4. Once DNS propagates, check **Enforce HTTPS**.

### Step 3 — Automatic Updates
Every day at **11:00 AM & 11:00 PM IST** (and on every push to `main` or manual click under **Actions → Scrape & Deploy GitHub Pages → Run workflow**), GitHub Actions scrapes fresh IT & Non-IT jobs, exports `static-data/*.json`, builds `frontend/dist/`, and redeploys live.

---

## 4. Free Hugging Face Static Space Deployment

Because free Hugging Face accounts host Static Spaces (no server backend), export your latest SQLite snapshot into JSON and build with `VITE_STATIC_MODE=true`:

```powershell
cd backend
.\.venv\Scripts\python.exe -m scripts.export_static

cd ..\frontend
$env:VITE_STATIC_MODE = "true"
npm run build
```

Upload the contents of `frontend/dist/` plus `README.md` (with `sdk: static` and `app_file: index.html` YAML frontmatter) to your Hugging Face Static Space.

---

## 4. Automated 12-Hour Scheduling (11:00 AM & 11:00 PM IST)

- **Built-in App Scheduler:** Runs automatically whenever the FastAPI server is up (`Asia/Kolkata` timezone).
- **Windows Task Scheduler:** Run [register_windows_task.ps1](../register_windows_task.ps1) in PowerShell to trigger scrapes at 11:00 AM & 11:00 PM daily even when the UI is closed.
- **GitHub Actions Cron:** Included at [.github/workflows/scrape.yml](../.github/workflows/scrape.yml) (`30 5 * * *` and `30 17 * * *` UTC).
