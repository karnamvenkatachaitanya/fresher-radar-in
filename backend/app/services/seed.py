"""Seeds the public ATS company registry into SQLite on startup."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path

import yaml

from app.db import DATA_DIR, DB_PATH, get_conn, init_db
from app.fetchers.generic_career import detect_ats_from_url
from app.models import load_companies

log = logging.getLogger(__name__)


def seed_database(db_path: Path = DB_PATH) -> dict[str, int]:
    init_db(db_path)
    companies_path = DATA_DIR / "companies.yaml"
    community_path = DATA_DIR / "community_sources.yaml"
    counts = {"companies": 0, "community_sources": 0}

    with get_conn(db_path) as conn:
        if companies_path.exists():
            companies = load_companies(companies_path)
            for c in companies:
                conn.execute(
                    """
                    INSERT INTO companies (slug, name, tier, tag, ats, careers_url, enabled, ats_config_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(slug) DO UPDATE SET
                        name = excluded.name, tier = excluded.tier, tag = excluded.tag,
                        ats = excluded.ats, careers_url = excluded.careers_url,
                        enabled = excluded.enabled, ats_config_json = excluded.ats_config_json
                    """,
                    (
                        c.slug,
                        c.name,
                        c.tier,
                        c.tag,
                        c.ats.value,
                        c.careers_url,
                        int(c.enabled),
                        json.dumps(c.ats_config),
                    ),
                )
            counts["companies"] = len(companies)

        if community_path.exists():
            raw = yaml.safe_load(community_path.read_text(encoding="utf-8")) or {}
            items = raw.get("sources") or []
            now_iso = datetime.now(UTC).isoformat()
            for item in items:
                if not isinstance(item, dict):
                    continue
                url = str(item.get("url") or "").strip()
                name = str(item.get("name") or "").strip()
                if not url or not name:
                    continue
                detected, _ = detect_ats_from_url(url)
                domain = item.get("domain") if item.get("domain") in ("IT", "Non-IT") else "IT"
                conn.execute(
                    """
                    INSERT INTO custom_sources (name, url, tag, domain, ats_hint, detected_ats, enabled, created_at)
                    VALUES (?, ?, ?, ?, 'auto', ?, 1, ?)
                    ON CONFLICT(url) DO UPDATE SET
                        name = excluded.name, tag = excluded.tag, domain = excluded.domain, enabled = 1
                    """,
                    (name, url, str(item.get("tag") or "Community"), domain, str(item.get("detected_ats") or detected), now_iso),
                )
                counts["community_sources"] += 1

    log.info("Seeded clean company registry: %s", counts)
    return counts
