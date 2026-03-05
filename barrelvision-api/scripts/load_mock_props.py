#!/usr/bin/env python3
"""
Load mock prop lines and projections for demo/testing.

Usage:
    python -m scripts.load_mock_props                  # default: today
    python -m scripts.load_mock_props --date 2025-06-15
    python -m scripts.load_mock_props --days-back 7    # load last 7 days
"""

import sys, argparse
from datetime import date, timedelta

sys.path.insert(0, ".")

from app.database import SessionLocal, engine, Base
from app.models import Batter, BatterProp, BatterPropProjection, BatterSeasonStats
from props.providers.mock import MockProvider
from prop_model.simple_proj import project_batter


def load_props(target_date: date, session):
    """Insert mock props + projections for target_date."""
    provider = MockProvider()
    rows = provider.get_props(target_date)
    inserted = 0
    for r in rows:
        exists = (
            session.query(BatterProp)
            .filter_by(batter_id=r["batter_id"], game_date=r["game_date"], market=r["market"])
            .first()
        )
        if exists:
            continue
        session.add(BatterProp(**{k: v for k, v in r.items() if k != "source"}))
        inserted += 1
    session.commit()
    print(f"  Props inserted for {target_date}: {inserted}")

    # Projections for every batter that has season stats
    all_stats = session.query(BatterSeasonStats).filter_by(season=2025).all()
    proj_inserted = 0
    for stats in all_stats:
        exists = (
            session.query(BatterPropProjection)
            .filter_by(batter_id=stats.batter_id, game_date=target_date, model_version="v1_simple")
            .first()
        )
        if exists:
            continue
        proj = project_batter(stats, target_date)
        session.add(BatterPropProjection(
            batter_id=stats.batter_id,
            game_date=target_date,
            season=2025,
            model_version="v1_simple",
            **proj,
        ))
        proj_inserted += 1
    session.commit()
    print(f"  Projections inserted for {target_date}: {proj_inserted}")


def main():
    parser = argparse.ArgumentParser(description="Load mock props into BarrelVision DB")
    parser.add_argument("--date", type=str, default=None, help="Specific date (YYYY-MM-DD)")
    parser.add_argument("--days-back", type=int, default=0, help="Also load this many previous days")
    args = parser.parse_args()

    target = date.fromisoformat(args.date) if args.date else date.today()
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()

    dates = [target - timedelta(days=i) for i in range(args.days_back + 1)]
    dates.sort()

    print(f"Loading mock props for {len(dates)} date(s) …")
    for d in dates:
        load_props(d, session)

    session.close()
    print("✓ Done")


if __name__ == "__main__":
    main()
