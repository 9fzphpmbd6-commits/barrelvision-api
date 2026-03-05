#!/usr/bin/env python3
"""
Seed the database with realistic demo data for development.
Creates ~60 batters with full season stats, pitch events, props, and projections.
"""

import sys
import random
import math
import json
from datetime import date, timedelta

import numpy as np

sys.path.insert(0, ".")
from app.database import engine, Base, SessionLocal
from app.models import Batter, PitchEvent, BatterSeasonStats, BatterProp, BatterPropProjection

random.seed(42)
np.random.seed(42)

SEASON = 2025

# Real MLB players with approximate skill profiles
PLAYERS = [
    (592450, "Aaron Judge", "NYY", "R", "RF", {"ev": 95.5, "barrel": 0.22, "ba": 0.270, "hr": 58, "pa": 650}),
    (660271, "Shohei Ohtani", "LAD", "L", "DH", {"ev": 93.0, "barrel": 0.18, "ba": 0.295, "hr": 54, "pa": 636}),
    (605141, "Mookie Betts", "LAD", "R", "SS", {"ev": 90.5, "barrel": 0.12, "ba": 0.285, "hr": 24, "pa": 620}),
    (665742, "Juan Soto", "NYM", "L", "RF", {"ev": 91.5, "barrel": 0.15, "ba": 0.282, "hr": 35, "pa": 640}),
    (518692, "Freddie Freeman", "LAD", "L", "1B", {"ev": 91.0, "barrel": 0.12, "ba": 0.295, "hr": 22, "pa": 630}),
    (660670, "Ronald Acuna Jr.", "ATL", "R", "RF", {"ev": 91.0, "barrel": 0.14, "ba": 0.277, "hr": 30, "pa": 600}),
    (545361, "Mike Trout", "LAA", "R", "CF", {"ev": 92.0, "barrel": 0.16, "ba": 0.260, "hr": 28, "pa": 500}),
    (608369, "Corey Seager", "TEX", "L", "SS", {"ev": 92.5, "barrel": 0.15, "ba": 0.275, "hr": 33, "pa": 620}),
    (670541, "Yordan Alvarez", "HOU", "L", "DH", {"ev": 93.5, "barrel": 0.18, "ba": 0.290, "hr": 35, "pa": 590}),
    (621566, "Matt Olson", "ATL", "L", "1B", {"ev": 91.5, "barrel": 0.14, "ba": 0.250, "hr": 30, "pa": 630}),
    (668939, "Bobby Witt Jr.", "KC", "R", "SS", {"ev": 90.0, "barrel": 0.11, "ba": 0.290, "hr": 32, "pa": 650}),
    (666971, "Gunnar Henderson", "BAL", "L", "SS", {"ev": 91.5, "barrel": 0.14, "ba": 0.275, "hr": 35, "pa": 640}),
    (669257, "Julio Rodriguez", "SEA", "R", "CF", {"ev": 92.0, "barrel": 0.13, "ba": 0.268, "hr": 26, "pa": 610}),
    (673357, "Elly De La Cruz", "CIN", "S", "SS", {"ev": 91.0, "barrel": 0.12, "ba": 0.255, "hr": 28, "pa": 600}),
    (664023, "Trea Turner", "PHI", "R", "SS", {"ev": 89.0, "barrel": 0.09, "ba": 0.275, "hr": 21, "pa": 610}),
    (641355, "Rafael Devers", "BOS", "L", "3B", {"ev": 92.0, "barrel": 0.14, "ba": 0.278, "hr": 33, "pa": 640}),
    (665489, "Fernando Tatis Jr.", "SD", "R", "RF", {"ev": 91.5, "barrel": 0.15, "ba": 0.272, "hr": 30, "pa": 580}),
    (571448, "Bryce Harper", "PHI", "L", "1B", {"ev": 92.5, "barrel": 0.16, "ba": 0.280, "hr": 30, "pa": 610}),
    (677951, "Corbin Carroll", "ARI", "L", "CF", {"ev": 88.5, "barrel": 0.09, "ba": 0.262, "hr": 20, "pa": 620}),
    (543829, "Marcus Semien", "TEX", "R", "2B", {"ev": 89.5, "barrel": 0.10, "ba": 0.265, "hr": 25, "pa": 640}),
    (666176, "Adley Rutschman", "BAL", "S", "C", {"ev": 90.0, "barrel": 0.11, "ba": 0.268, "hr": 22, "pa": 600}),
    (669016, "Vladimir Guerrero Jr.", "TOR", "R", "1B", {"ev": 92.0, "barrel": 0.13, "ba": 0.285, "hr": 30, "pa": 640}),
    (543685, "Jose Ramirez", "CLE", "S", "3B", {"ev": 90.5, "barrel": 0.11, "ba": 0.275, "hr": 28, "pa": 620}),
    (665487, "Kyle Tucker", "CHC", "L", "RF", {"ev": 91.0, "barrel": 0.13, "ba": 0.280, "hr": 29, "pa": 590}),
    (663656, "Pete Alonso", "NYM", "R", "1B", {"ev": 92.5, "barrel": 0.15, "ba": 0.248, "hr": 38, "pa": 630}),
    (650391, "Willy Adames", "SF", "R", "SS", {"ev": 89.5, "barrel": 0.11, "ba": 0.252, "hr": 30, "pa": 620}),
    (596019, "Manny Machado", "SD", "R", "3B", {"ev": 91.0, "barrel": 0.12, "ba": 0.268, "hr": 25, "pa": 610}),
    (572041, "Christian Yelich", "MIL", "L", "LF", {"ev": 89.5, "barrel": 0.10, "ba": 0.272, "hr": 18, "pa": 580}),
    (694497, "Jackson Chourio", "MIL", "R", "CF", {"ev": 89.0, "barrel": 0.10, "ba": 0.265, "hr": 22, "pa": 590}),
    (682928, "Jackson Merrill", "SD", "L", "CF", {"ev": 90.0, "barrel": 0.11, "ba": 0.270, "hr": 24, "pa": 600}),
    (666182, "Spencer Torkelson", "DET", "R", "1B", {"ev": 90.5, "barrel": 0.12, "ba": 0.245, "hr": 22, "pa": 550}),
    (666157, "Anthony Volpe", "NYY", "R", "SS", {"ev": 87.5, "barrel": 0.07, "ba": 0.252, "hr": 16, "pa": 620}),
    (681082, "CJ Abrams", "WSH", "L", "SS", {"ev": 88.0, "barrel": 0.08, "ba": 0.255, "hr": 18, "pa": 610}),
    (596115, "J.P. Crawford", "SEA", "L", "SS", {"ev": 87.0, "barrel": 0.06, "ba": 0.260, "hr": 10, "pa": 580}),
    (674520, "Jarren Duran", "BOS", "L", "CF", {"ev": 89.0, "barrel": 0.09, "ba": 0.278, "hr": 21, "pa": 620}),
    (656941, "Kyle Schwarber", "PHI", "L", "DH", {"ev": 92.0, "barrel": 0.16, "ba": 0.235, "hr": 38, "pa": 610}),
    (543760, "Mike Yastrzemski", "SF", "L", "RF", {"ev": 88.0, "barrel": 0.08, "ba": 0.255, "hr": 15, "pa": 520}),
    (670032, "Riley Greene", "DET", "L", "CF", {"ev": 89.5, "barrel": 0.10, "ba": 0.268, "hr": 20, "pa": 590}),
    (607043, "Ozzie Albies", "ATL", "S", "2B", {"ev": 89.0, "barrel": 0.09, "ba": 0.265, "hr": 22, "pa": 600}),
    (592885, "Giancarlo Stanton", "NYY", "R", "DH", {"ev": 95.0, "barrel": 0.20, "ba": 0.238, "hr": 27, "pa": 470}),
    (547989, "Austin Riley", "ATL", "R", "3B", {"ev": 91.5, "barrel": 0.13, "ba": 0.265, "hr": 30, "pa": 620}),
    (680757, "Anthony Santander", "TOR", "S", "RF", {"ev": 91.0, "barrel": 0.13, "ba": 0.255, "hr": 35, "pa": 610}),
    (664702, "Byron Buxton", "MIN", "R", "CF", {"ev": 92.5, "barrel": 0.15, "ba": 0.252, "hr": 24, "pa": 480}),
    (663993, "Bo Bichette", "TOR", "R", "SS", {"ev": 89.0, "barrel": 0.08, "ba": 0.268, "hr": 18, "pa": 590}),
    (671096, "Masataka Yoshida", "BOS", "L", "DH", {"ev": 88.0, "barrel": 0.07, "ba": 0.285, "hr": 14, "pa": 560}),
    (543333, "Nolan Arenado", "HOU", "R", "3B", {"ev": 90.5, "barrel": 0.11, "ba": 0.262, "hr": 22, "pa": 600}),
    (672284, "Marcell Ozuna", "ATL", "R", "DH", {"ev": 92.0, "barrel": 0.14, "ba": 0.268, "hr": 32, "pa": 610}),
    (608336, "George Springer", "TOR", "R", "DH", {"ev": 90.0, "barrel": 0.10, "ba": 0.258, "hr": 20, "pa": 560}),
    (682998, "Wyatt Langford", "TEX", "R", "LF", {"ev": 89.5, "barrel": 0.10, "ba": 0.260, "hr": 20, "pa": 570}),
    (669015, "Cody Bellinger", "CHC", "L", "CF", {"ev": 90.0, "barrel": 0.11, "ba": 0.272, "hr": 22, "pa": 590}),
]

TEAMS_MAP = {p[2] for p in PLAYERS}

PITCH_TYPES = ["FF", "SI", "SL", "CH", "CU", "FC", "ST", "KC", "FS"]
PITCH_NAMES_MAP = {
    "FF": "4-Seam Fastball", "SI": "Sinker", "SL": "Slider", "CH": "Changeup",
    "CU": "Curveball", "FC": "Cutter", "ST": "Sweeper", "KC": "Knuckle Curve",
    "FS": "Splitter",
}

HIT_EVENTS = ["single", "double", "triple", "home_run"]
OUT_EVENTS = ["field_out", "grounded_into_double_play", "force_out", "fielders_choice", "fielders_choice_out", "double_play"]
SO_EVENT = "strikeout"
BB_EVENT = "walk"

ALL_TEAMS = ["NYY", "LAD", "ATL", "HOU", "TEX", "BAL", "PHI", "SD", "ARI", "MIL",
             "SEA", "CLE", "BOS", "NYM", "TOR", "KC", "MIN", "CIN", "SF", "DET",
             "CHC", "WSH", "LAA", "STL", "TB", "OAK", "PIT", "MIA", "COL", "CWS"]


def _generate_ev(profile):
    """Generate exit velocity based on player profile."""
    base_ev = profile["ev"]
    return round(np.random.normal(base_ev, 8.0), 1)


def _generate_la():
    return round(np.random.normal(12.0, 15.0), 1)


def _is_barrel(ev, la):
    if ev < 98.0:
        return False
    la_min = max(26.0 - (ev - 98.0) * 2.0, 8.0)
    la_max = min(30.0 + (ev - 98.0) * 2.0, 50.0)
    return la_min <= la <= la_max


def _compute_spray_angle(hc_x, hc_y):
    x = hc_x - 125.42
    y = 198.27 - hc_y
    if y <= 0:
        return None
    return round(math.degrees(math.atan2(x, y)), 1)


def seed_database():
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()

    # Clear existing data
    session.query(BatterPropProjection).delete()
    session.query(BatterProp).delete()
    session.query(BatterSeasonStats).delete()
    session.query(PitchEvent).delete()
    session.query(Batter).delete()
    session.commit()

    print("Seeding batters …")
    for pid, name, team, bats, pos, _ in PLAYERS:
        headshot = f"https://img.mlbstatic.com/mlb-photos/image/upload/d_people:generic:headshot:67:current.png/w_213,q_auto:best/v1/people/{pid}/headshot/67/current"
        session.add(Batter(
            batter_id=pid, full_name=name, team=team, bats=bats,
            position=pos, headshot_url=headshot,
        ))
    session.commit()

    # Generate pitch events
    print("Generating pitch events …")
    game_dates = []
    d = date(2025, 3, 27)
    while d <= date(2025, 8, 31):
        # ~5 games per week per player
        if random.random() < 0.65:
            game_dates.append(d)
        d += timedelta(days=1)

    total_pitches = 0
    for pid, name, team, bats, pos, profile in PLAYERS:
        player_dates = random.sample(game_dates, min(len(game_dates), int(profile["pa"] / 3.8)))
        pitcher_ids = [random.randint(500000, 700000) for _ in range(20)]

        for gd in player_dates:
            opponent = random.choice([t for t in ALL_TEAMS if t != team])
            is_home = random.random() < 0.5
            home_team = team if is_home else opponent
            away_team = opponent if is_home else team
            topbot = "Bot" if is_home else "Top"
            game_pk = random.randint(700000, 799999)

            n_pa = random.randint(3, 5)
            pitch_num = 0

            for ab_num in range(1, n_pa + 1):
                pitcher = random.choice(pitcher_ids)
                p_throws = random.choice(["R", "R", "R", "L"])  # ~75% RHP
                balls = 0
                strikes = 0
                n_pitches_pa = random.randint(1, 8)

                for p_in_pa in range(n_pitches_pa):
                    pitch_num += 1
                    pt = random.choice(PITCH_TYPES)
                    count_str = f"{balls}-{strikes}"

                    is_last = (p_in_pa == n_pitches_pa - 1)
                    ev = None
                    la = None
                    hc_x = None
                    hc_y = None
                    spray = None
                    xba = None
                    xwoba = None
                    event = None
                    barrel = False
                    desc_text = ""
                    pitch_result = "S"

                    if is_last:
                        # Determine PA outcome
                        r = random.random()
                        if r < profile["ba"] * 0.95:
                            # Hit
                            ev = _generate_ev(profile)
                            ev = max(ev, 60)
                            la = _generate_la()
                            barrel = _is_barrel(ev, la)

                            hr_chance = profile["hr"] / profile["pa"]
                            if random.random() < hr_chance:
                                event = "home_run"
                                ev = max(ev, 98)
                                la = abs(np.random.normal(28, 5))
                            elif random.random() < 0.06:
                                event = "triple"
                            elif random.random() < 0.22:
                                event = "double"
                            else:
                                event = "single"

                            hc_x = round(np.random.normal(125, 35), 1)
                            hc_y = round(np.random.normal(150, 30), 1)
                            hc_x = max(30, min(220, hc_x))
                            hc_y = max(50, min(210, hc_y))
                            spray = _compute_spray_angle(hc_x, hc_y)
                            xba = round(min(max(np.random.normal(0.350, 0.15), 0), 1), 3)
                            xwoba = round(min(max(np.random.normal(0.400, 0.12), 0), 1), 3)
                            pitch_result = "X"
                            desc_text = f"{name} {event.replace('_', ' ')}"
                        elif r < profile["ba"] * 0.95 + 0.20:
                            # Strikeout
                            event = "strikeout"
                            pitch_result = "S"
                            desc_text = f"{name} strikes out"
                            strikes = 2
                        elif r < profile["ba"] * 0.95 + 0.30:
                            # Walk
                            event = "walk"
                            pitch_result = "B"
                            desc_text = f"{name} walks"
                            balls = 3
                        else:
                            # Out in play
                            event = random.choice(OUT_EVENTS)
                            ev = _generate_ev(profile)
                            la = _generate_la()
                            barrel = _is_barrel(ev, la) if ev and la else False
                            hc_x = round(np.random.normal(125, 40), 1)
                            hc_y = round(np.random.normal(140, 35), 1)
                            hc_x = max(30, min(220, hc_x))
                            hc_y = max(50, min(210, hc_y))
                            spray = _compute_spray_angle(hc_x, hc_y)
                            xba = round(min(max(np.random.normal(0.180, 0.10), 0), 1), 3)
                            xwoba = round(min(max(np.random.normal(0.200, 0.08), 0), 1), 3)
                            pitch_result = "X"
                            desc_text = f"{name} {event.replace('_', ' ')}"
                    else:
                        # Non-terminal pitch
                        if random.random() < 0.45:
                            pitch_result = "B"
                            balls = min(balls + 1, 3)
                            desc_text = "Ball"
                        else:
                            pitch_result = "S"
                            strikes = min(strikes + 1, 2)
                            desc_text = random.choice(["Called Strike", "Swinging Strike", "Foul"])

                    session.add(PitchEvent(
                        game_date=gd,
                        game_pk=game_pk,
                        batter_id=pid,
                        pitcher_id=pitcher,
                        pitch_type=pt,
                        pitch_name=PITCH_NAMES_MAP.get(pt, pt),
                        pitch_number=pitch_num,
                        at_bat_number=ab_num,
                        balls=balls,
                        strikes=strikes,
                        outs_when_up=random.randint(0, 2),
                        inning=random.randint(1, 9),
                        inning_topbot=topbot,
                        count_str=count_str,
                        on_1b=random.random() < 0.25,
                        on_2b=random.random() < 0.12,
                        on_3b=random.random() < 0.06,
                        description=desc_text,
                        events=event,
                        type=pitch_result,
                        launch_speed=ev,
                        launch_angle=la,
                        hc_x=hc_x,
                        hc_y=hc_y,
                        spray_angle=spray,
                        estimated_ba_using_speedangle=xba,
                        estimated_woba_using_speedangle=xwoba,
                        barrel=barrel,
                        home_team=home_team,
                        away_team=away_team,
                        stand=bats if bats != "S" else random.choice(["L", "R"]),
                        p_throws=p_throws,
                        season=SEASON,
                    ))
                    total_pitches += 1

        if total_pitches % 5000 == 0:
            session.commit()
            print(f"  {total_pitches} pitches …")

    session.commit()
    print(f"  Total: {total_pitches} pitch events")

    # Rebuild aggregates
    print("Computing season aggregates …")
    from scripts.rebuild_aggregates import rebuild_for_batter
    for pid, name, team, bats, pos, profile in PLAYERS:
        rebuild_for_batter(session, pid, SEASON)
    session.commit()

    # Generate props
    print("Seeding props …")
    today = date.today()
    prop_players = PLAYERS[:20]  # Top 20 players get props
    for pid, name, team, bats, pos, profile in prop_players:
        for market, base_line in [("Hits", 1.5), ("Total Bases", 2.5), ("Home Runs", 0.5), ("Strikeouts", 1.5)]:
            session.add(BatterProp(
                batter_id=pid,
                game_date=today,
                market=market,
                line=base_line,
                odds_over=-110 + random.randint(-15, 15),
                odds_under=-110 + random.randint(-15, 15),
                sportsbook=random.choice(["DraftKings", "FanDuel", "BetMGM"]),
                source="manual_stub",
            ))
    session.commit()

    # Generate projections
    print("Generating projections …")
    from prop_model.simple_proj import project_batter
    all_stats = session.query(BatterSeasonStats).filter_by(season=SEASON).all()
    for stats in all_stats:
        proj = project_batter(stats, today)
        session.add(BatterPropProjection(
            batter_id=stats.batter_id,
            game_date=today,
            season=SEASON,
            model_version="v1_simple",
            **proj,
        ))
    session.commit()

    session.close()
    print(f"✓ Database seeded: {len(PLAYERS)} batters, {total_pitches} pitches")


if __name__ == "__main__":
    seed_database()
