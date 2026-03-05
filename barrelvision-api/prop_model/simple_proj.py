#!/usr/bin/env python3
"""
Simple projection engine for player props.

Uses season stats, Statcast metrics, and handedness splits to produce
naive projections for hits, total bases, HR probability, and K probability.

Usage:
    python -m prop_model.simple_proj --season 2024
"""

import argparse
import sys
from datetime import date

sys.path.insert(0, ".")
from app.database import engine, Base, SessionLocal
from app.models import BatterSeasonStats, BatterPropProjection


def project_batter(stats: BatterSeasonStats, game_date: date) -> dict:
    """
    Produce naive projections for a single batter.

    Logic:
    - Expected hits per game ≈ BA * ~4 PA/game, boosted by xBA if available
    - Expected total bases ≈ SLG * ~4 AB/game, boosted by barrel rate
    - HR probability ≈ HR/PA with Statcast adjustment
    - K probability ≈ SO/PA
    """
    pa = max(stats.pa, 1)
    ab = max(stats.ab, 1)

    # Base rates
    ba = stats.ba or 0.0
    slg = stats.slg or 0.0
    hr_rate = stats.home_runs / pa if stats.home_runs else 0.0
    k_rate = stats.strikeouts / pa if stats.strikeouts else 0.0
    bb_rate = stats.walks / pa if stats.walks else 0.0

    # Statcast adjustments
    xwoba = stats.xwoba or 0.0
    barrel_rate = stats.barrel_rate or 0.0
    hard_hit_rate = stats.hard_hit_rate or 0.0
    xba = stats.xba or ba

    # Blended BA: 60% actual, 40% expected
    blended_ba = ba * 0.6 + xba * 0.4

    # Assume ~3.8 PA per game
    pa_per_game = 3.8

    # Expected hits
    expected_hits = round(blended_ba * pa_per_game, 2)

    # Expected total bases: use SLG boosted by barrel rate
    slg_boost = 1.0 + barrel_rate * 0.3  # barrels → extra bases
    expected_tb = round(slg * pa_per_game * slg_boost * 0.95, 2)

    # HR probability per game
    # Boost by barrel rate (barrels correlate strongly with HR)
    hr_prob = round(min(1 - (1 - hr_rate) ** pa_per_game, 1.0), 3)
    if barrel_rate > 0.08:
        hr_prob = round(hr_prob * (1 + (barrel_rate - 0.08) * 5), 3)
    hr_prob = min(hr_prob, 0.95)

    # K probability (per game)
    k_prob = round(1 - (1 - k_rate) ** pa_per_game, 3)

    # Walk probability
    walk_prob = round(1 - (1 - bb_rate) ** pa_per_game, 3)

    # Expected runs (very rough: use OPS correlation)
    ops = stats.ops or 0.0
    expected_runs = round(ops * 0.35 * pa_per_game / 4, 2)

    return {
        "expected_hits": expected_hits,
        "expected_total_bases": expected_tb,
        "hr_prob": hr_prob,
        "k_prob": k_prob,
        "walk_prob": walk_prob,
        "expected_runs": expected_runs,
    }


def run_projections(season: int, game_date: date | None = None):
    """Run projections for all batters with season stats."""
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()

    if game_date is None:
        game_date = date.today()

    all_stats = session.query(BatterSeasonStats).filter_by(season=season).all()
    print(f"Generating projections for {len(all_stats)} batters …")

    count = 0
    for stats in all_stats:
        if stats.pa < 30:
            continue

        proj = project_batter(stats, game_date)

        existing = (
            session.query(BatterPropProjection)
            .filter_by(batter_id=stats.batter_id, game_date=game_date, model_version="v1_simple")
            .first()
        )
        if existing:
            for k, v in proj.items():
                setattr(existing, k, v)
        else:
            session.add(BatterPropProjection(
                batter_id=stats.batter_id,
                game_date=game_date,
                season=season,
                model_version="v1_simple",
                **proj,
            ))
        count += 1

    session.commit()
    session.close()
    print(f"✓ Projections generated for {count} batters")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--season", type=int, default=2024)
    args = parser.parse_args()
    run_projections(args.season)
