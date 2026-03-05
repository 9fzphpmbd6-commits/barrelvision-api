#!/usr/bin/env python3
"""
Backfill a full season of Statcast pitch-level data.

Usage:
    python -m scripts.backfill_season --season 2024

Pulls all pitch-level Statcast data via pybaseball and persists to the DB.
"""

import argparse
import math
import sys
from datetime import date, timedelta

import pandas as pd
from sqlalchemy import text

# Append parent so `app` package is importable when run as script
sys.path.insert(0, ".")
from app.database import engine, SessionLocal, Base
from app.models import PitchEvent, Batter


SEASON_DATES = {
    2024: (date(2024, 3, 28), date(2024, 9, 29)),
    2025: (date(2025, 3, 27), date(2025, 9, 28)),
}


def _compute_spray_angle(hc_x: float | None, hc_y: float | None) -> float | None:
    """Compute spray angle from Statcast hit coordinates."""
    if hc_x is None or hc_y is None:
        return None
    # Statcast coordinates: home plate ≈ (125.42, 198.27)
    import math
    x = hc_x - 125.42
    y = 198.27 - hc_y
    if y <= 0:
        return None
    angle_rad = math.atan2(x, y)
    return math.degrees(angle_rad)


def _is_barrel(launch_speed: float | None, launch_angle: float | None) -> bool:
    """Approximate Statcast barrel definition."""
    if launch_speed is None or launch_angle is None:
        return False
    if launch_speed < 98.0:
        return False
    # At 98 mph, barrel zone is 26-30 deg LA; zone expands 2 deg per mph up to ~50 deg
    la_min = 26.0 - (launch_speed - 98.0) * 2.0
    la_max = 30.0 + (launch_speed - 98.0) * 2.0
    la_min = max(la_min, 8.0)
    la_max = min(la_max, 50.0)
    return la_min <= launch_angle <= la_max


def fetch_statcast_chunk(start: date, end: date) -> pd.DataFrame:
    """Fetch Statcast data for a date range using pybaseball."""
    from pybaseball import statcast
    print(f"  Fetching {start} → {end} …")
    df = statcast(start_dt=str(start), end_dt=str(end))
    if df is None or df.empty:
        return pd.DataFrame()
    return df


def ingest_dataframe(df: pd.DataFrame, session) -> int:
    """Map a pybaseball statcast DataFrame to PitchEvent rows and bulk-upsert."""
    if df.empty:
        return 0

    rows_added = 0
    for _, row in df.iterrows():
        try:
            batter_id = int(row.get("batter", 0))
            if batter_id == 0:
                continue

            game_date_raw = row.get("game_date")
            if pd.isna(game_date_raw):
                continue
            game_date_val = pd.Timestamp(game_date_raw).date()

            ev = row.get("launch_speed")
            la = row.get("launch_angle")
            ev = float(ev) if pd.notna(ev) else None
            la = float(la) if pd.notna(la) else None

            hc_x = row.get("hc_x")
            hc_y = row.get("hc_y")
            hc_x = float(hc_x) if pd.notna(hc_x) else None
            hc_y = float(hc_y) if pd.notna(hc_y) else None

            pitch_evt = PitchEvent(
                game_date=game_date_val,
                game_pk=int(row["game_pk"]) if pd.notna(row.get("game_pk")) else None,
                batter_id=batter_id,
                pitcher_id=int(row["pitcher"]) if pd.notna(row.get("pitcher")) else None,
                pitch_type=str(row.get("pitch_type", "")) if pd.notna(row.get("pitch_type")) else None,
                pitch_name=str(row.get("pitch_name", "")) if pd.notna(row.get("pitch_name")) else None,
                pitch_number=int(row["pitch_number"]) if pd.notna(row.get("pitch_number")) else None,
                at_bat_number=int(row["at_bat_number"]) if pd.notna(row.get("at_bat_number")) else None,
                balls=int(row["balls"]) if pd.notna(row.get("balls")) else None,
                strikes=int(row["strikes"]) if pd.notna(row.get("strikes")) else None,
                outs_when_up=int(row["outs_when_up"]) if pd.notna(row.get("outs_when_up")) else None,
                inning=int(row["inning"]) if pd.notna(row.get("inning")) else None,
                inning_topbot=str(row.get("inning_topbot", "")) if pd.notna(row.get("inning_topbot")) else None,
                count_str=f"{int(row.get('balls', 0))}-{int(row.get('strikes', 0))}" if pd.notna(row.get("balls")) else None,
                on_1b=pd.notna(row.get("on_1b")),
                on_2b=pd.notna(row.get("on_2b")),
                on_3b=pd.notna(row.get("on_3b")),
                description=str(row.get("des", "")) if pd.notna(row.get("des")) else None,
                events=str(row.get("events", "")) if pd.notna(row.get("events")) else None,
                type=str(row.get("type", "")) if pd.notna(row.get("type")) else None,
                launch_speed=ev,
                launch_angle=la,
                hit_distance_sc=float(row["hit_distance_sc"]) if pd.notna(row.get("hit_distance_sc")) else None,
                hc_x=hc_x,
                hc_y=hc_y,
                spray_angle=_compute_spray_angle(hc_x, hc_y),
                estimated_ba_using_speedangle=float(row["estimated_ba_using_speedangle"]) if pd.notna(row.get("estimated_ba_using_speedangle")) else None,
                estimated_woba_using_speedangle=float(row["estimated_woba_using_speedangle"]) if pd.notna(row.get("estimated_woba_using_speedangle")) else None,
                babip_value=float(row["babip_value"]) if pd.notna(row.get("babip_value")) else None,
                iso_value=float(row["iso_value"]) if pd.notna(row.get("iso_value")) else None,
                barrel=_is_barrel(ev, la),
                home_team=str(row.get("home_team", "")) if pd.notna(row.get("home_team")) else None,
                away_team=str(row.get("away_team", "")) if pd.notna(row.get("away_team")) else None,
                stand=str(row.get("stand", "")) if pd.notna(row.get("stand")) else None,
                p_throws=str(row.get("p_throws", "")) if pd.notna(row.get("p_throws")) else None,
                season=game_date_val.year,
            )
            session.merge(pitch_evt)
            rows_added += 1
        except Exception as e:
            print(f"  ⚠ Skipping row: {e}")
            continue

    session.commit()
    return rows_added


def backfill_season(season_year: int):
    """Main entry point: pull a full season in weekly chunks."""
    Base.metadata.create_all(bind=engine)

    start, end = SEASON_DATES.get(season_year, (date(season_year, 3, 28), date(season_year, 9, 29)))
    print(f"Backfilling season {season_year}: {start} → {end}")

    session = SessionLocal()
    total = 0
    chunk_start = start
    while chunk_start <= end:
        chunk_end = min(chunk_start + timedelta(days=6), end)
        try:
            df = fetch_statcast_chunk(chunk_start, chunk_end)
            n = ingest_dataframe(df, session)
            total += n
            print(f"  Ingested {n} pitch events ({total} total)")
        except Exception as e:
            print(f"  ✗ Error for {chunk_start}–{chunk_end}: {e}")
        chunk_start = chunk_end + timedelta(days=1)

    session.close()
    print(f"✓ Backfill complete: {total} pitch events for {season_year}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Backfill Statcast season data")
    parser.add_argument("--season", type=int, default=2024, help="Season year")
    args = parser.parse_args()
    backfill_season(args.season)
