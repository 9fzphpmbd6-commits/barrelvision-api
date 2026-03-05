#!/usr/bin/env python3
"""
Update batter metadata from MLB Stats API.

Usage:
    python -m scripts.update_batters --season 2024
"""

import argparse
import sys

sys.path.insert(0, ".")

from app.database import engine, Base, SessionLocal
from app.models import Batter


def update_batters(season: int):
    """Fetch all MLB team rosters and upsert batter metadata."""
    Base.metadata.create_all(bind=engine)

    try:
        import statsapi
    except ImportError:
        print("⚠ MLB-StatsAPI not installed. Install with: pip install MLB-StatsAPI")
        return

    session = SessionLocal()
    teams = statsapi.get("teams", {"sportId": 1, "season": season})
    count = 0

    for team in teams.get("teams", []):
        team_abbr = team.get("abbreviation", "")
        team_id = team["id"]
        try:
            roster = statsapi.get("team_roster", {"teamId": team_id, "rosterType": "active", "season": season})
        except Exception:
            try:
                roster = statsapi.get("team_roster", {"teamId": team_id, "season": season})
            except Exception as e:
                print(f"  ⚠ Cannot get roster for {team_abbr}: {e}")
                continue

        for entry in roster.get("roster", []):
            person = entry.get("person", {})
            player_id = person.get("id")
            if not player_id:
                continue

            position = entry.get("position", {}).get("abbreviation", "")
            # Skip pitchers
            if position == "P":
                continue

            full_name = person.get("fullName", "Unknown")

            # Try to get detailed info
            try:
                detail = statsapi.get("person", {"personId": player_id})
                pdata = detail.get("people", [{}])[0]
                bats = pdata.get("batSide", {}).get("code", "")
                throws = pdata.get("pitchHand", {}).get("code", "")
                height = pdata.get("height", "")
                weight = pdata.get("weight")
            except Exception:
                bats, throws, height, weight = "", "", "", None

            headshot = f"https://img.mlbstatic.com/mlb-photos/image/upload/d_people:generic:headshot:67:current.png/w_213,q_auto:best/v1/people/{player_id}/headshot/67/current"

            existing = session.query(Batter).filter_by(batter_id=player_id).first()
            if existing:
                existing.full_name = full_name
                existing.team = team_abbr
                existing.position = position
                existing.bats = bats
                existing.throws = throws
                existing.height = height
                existing.weight = weight
                existing.headshot_url = headshot
            else:
                session.add(Batter(
                    batter_id=player_id,
                    full_name=full_name,
                    team=team_abbr,
                    position=position,
                    bats=bats,
                    throws=throws,
                    height=height,
                    weight=weight,
                    headshot_url=headshot,
                ))
            count += 1

        print(f"  {team_abbr}: roster updated")

    session.commit()
    session.close()
    print(f"✓ Updated {count} position players across all teams")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--season", type=int, default=2024)
    args = parser.parse_args()
    update_batters(args.season)
