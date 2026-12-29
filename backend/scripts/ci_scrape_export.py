"""CI runner: seeds clean registry, runs 12-hour IT + Non-IT scrape, and exports static JSON safely."""

from __future__ import annotations

import asyncio
import sqlite3
from pathlib import Path

from app.services.scheduler import execute_scheduled_scrape
from app.services.seed import seed_database


def main() -> None:
    print("SEED:", seed_database())
    try:
        res = asyncio.run(execute_scheduled_scrape())
        print("SCRAPE:", res)
    except Exception as exc:
        print("SCRAPE WARNING (continuing with safety check):", exc)

    db = Path("data/fresher_radar.db")
    cnt = 0
    if db.exists():
        con = sqlite3.connect(db)
        try:
            cnt = con.execute("SELECT COUNT(*) FROM jobs WHERE status = 'open'").fetchone()[0]
        finally:
            con.close()

    print("Scraped open jobs in DB:", cnt)
    if cnt >= 10:
        from scripts.export_static import export_all

        export_all()
    else:
        print("Keeping existing static-data snapshot (scrape count below safety threshold).")


if __name__ == "__main__":
    main()
