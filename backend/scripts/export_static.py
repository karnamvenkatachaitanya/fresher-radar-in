"""Export the live SQLite database into static JSON files for free Hugging Face Static Spaces hosting."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

OUT_DIR = Path(__file__).resolve().parent.parent.parent / "frontend" / "public" / "static-data"


def export_all() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    client = TestClient(app)

    health = client.get("/api/health").json()
    health["static_mode"] = True
    health["active_scrape"] = {"running": False, "run_id": None}

    # Fetch ALL open jobs cleanly in batches (limit max 200 per request)
    all_jobs = []
    offset = 0
    while True:
        res = client.get(f"/api/jobs?limit=200&offset={offset}&sort=fit").json()
        chunk = res.get("data") or []
        if not chunk:
            break
        all_jobs.extend(chunk)
        total = (res.get("meta") or {}).get("total", len(all_jobs))
        offset += len(chunk)
        if offset >= total:
            break

    facets = client.get("/api/facets").json()
    analytics = client.get("/api/analytics").json()
    companies = client.get("/api/companies?enabled_only=false").json().get("data") or []
    runs = client.get("/api/scrape/runs?limit=15").json().get("data") or []
    custom_sources = client.get("/api/custom-sources").json().get("data") or []
    scheduler = client.get("/api/scheduler/status").json().get("data") or {}

    files = {
        "health.json": health,
        "jobs.json": all_jobs,
        "facets.json": facets,
        "analytics.json": analytics,
        "companies.json": companies,
        "runs.json": runs,
        "custom_sources.json": custom_sources,
        "scheduler.json": scheduler,
    }
    for name, data in files.items():
        target = OUT_DIR / name
        target.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"Wrote {target.name}: {target.stat().st_size / 1024:.1f} KB")
    print(f"TOTAL EXPORTED OPEN JOBS: {len(all_jobs)}")


if __name__ == "__main__":
    export_all()
