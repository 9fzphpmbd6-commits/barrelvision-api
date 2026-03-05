#!/usr/bin/env python3
"""
Daily ingestion of Statcast data (today + yesterday).

Usage:
    python -m scripts.ingest_daily

Intended to be run via cron daily during the MLB season.
"""

import sys
from datetime import date, timedelta

sys.path.insert(0, ".")
from app.database import engine, Base, SessionLocal
from scripts.backfill_season import fetch_statcast_chunk, ingest_dataframe


def ingest_daily():
    """Fetch and ingest yesterday's and today's Statcast data."""
    Base.metadata.create_all(bind=engine)

    today = date.today()
    yesterday = today - timedelta(days=1)

    session = SessionLocal()
    total = 0

    for d in [yesterday, today]:
        print(f"Ingesting {d} …")
        try:
            df = fetch_statcast_chunk(d, d)
            n = ingest_dataframe(df, session)
            total += n
            print(f"  → {n} pitch events")
        except Exception as e:
            print(f"  ✗ Error: {e}")

    session.close()
    print(f"✓ Daily ingestion complete: {total} new pitch events")


if __name__ == "__main__":
    ingest_daily()
