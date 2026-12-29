"""Seeds the public ATS company registry into SQLite on startup."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from app.db import DATA_DIR, DB_PATH, get_conn, init_db
from app.models import load_companies

log = logging.getLogger(__name__)


def seed_database(db_path: Path = DB_PATH) -> dict[str, int]:
    init_db(db_path)
    companies_path = DATA_DIR / "companies.yaml"
    counts = {"companies": 0}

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

    log.info("Seeded clean company registry: %s", counts)
    return counts
