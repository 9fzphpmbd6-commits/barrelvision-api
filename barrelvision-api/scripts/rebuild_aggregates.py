#!/usr/bin/env python3
"""
Rebuild aggregated batter season stats from pitch_events.

Usage:
    python -m scripts.rebuild_aggregates --season 2024

Computes traditional stats, Statcast quality-of-contact, and split stats.
"""

import argparse
import sys
import json
import math

import numpy as np
from sqlalchemy import func, case, and_, or_

sys.path.insert(0, ".")
from app.database import engine, Base, SessionLocal
from app.models import PitchEvent, BatterSeasonStats, Batter


# Hit event names
HIT_EVENTS = {"single", "double", "triple", "home_run"}
AB_EVENTS = {"single", "double", "triple", "home_run",
             "strikeout", "field_out", "grounded_into_double_play",
             "force_out", "fielders_choice", "fielders_choice_out",
             "double_play", "triple_play", "field_error",
             "strikeout_double_play"}
PA_EVENTS = AB_EVENTS | {"walk", "hit_by_pitch", "sac_fly", "sac_bunt",
                          "sac_fly_double_play", "catcher_interf",
                          "intent_walk"}


def _safe_div(a, b, default=0.0):
    return round(a / b, 3) if b > 0 else default


def _compute_splits(pitches, split_key_fn):
    """Compute split stats grouped by a key function."""
    splits = {}
    for p in pitches:
        key = split_key_fn(p)
        if key is None:
            continue
        if key not in splits:
            splits[key] = {"pa": 0, "ab": 0, "h": 0, "hr": 0, "bb": 0, "so": 0,
                           "ev_sum": 0, "ev_count": 0, "xwoba_sum": 0, "xwoba_count": 0}
        s = splits[key]
        if p.events and p.events in PA_EVENTS:
            s["pa"] += 1
        if p.events and p.events in AB_EVENTS:
            s["ab"] += 1
        if p.events and p.events in HIT_EVENTS:
            s["h"] += 1
        if p.events == "home_run":
            s["hr"] += 1
        if p.events in ("walk", "intent_walk"):
            s["bb"] += 1
        if p.events and "strikeout" in p.events:
            s["so"] += 1
        if p.launch_speed is not None:
            s["ev_sum"] += p.launch_speed
            s["ev_count"] += 1
        if p.estimated_woba_using_speedangle is not None:
            s["xwoba_sum"] += p.estimated_woba_using_speedangle
            s["xwoba_count"] += 1

    # Derive rates
    for key, s in splits.items():
        s["ba"] = _safe_div(s["h"], s["ab"])
        s["avg_ev"] = round(s["ev_sum"] / s["ev_count"], 1) if s["ev_count"] > 0 else None
        s["xwoba"] = round(s["xwoba_sum"] / s["xwoba_count"], 3) if s["xwoba_count"] > 0 else None
        s["k_rate"] = _safe_div(s["so"], s["pa"])
        s["bb_rate"] = _safe_div(s["bb"], s["pa"])
        # Clean up temp fields
        del s["ev_sum"], s["ev_count"], s["xwoba_sum"], s["xwoba_count"]

    return splits


def rebuild_for_batter(session, batter_id: int, season: int):
    """Compute and upsert season stats for one batter."""
    pitches = (
        session.query(PitchEvent)
        .filter(PitchEvent.batter_id == batter_id, PitchEvent.season == season)
        .all()
    )
    if not pitches:
        return None

    # ── Traditional stats ────────────────────────────────────────────
    pa = sum(1 for p in pitches if p.events and p.events in PA_EVENTS)
    ab = sum(1 for p in pitches if p.events and p.events in AB_EVENTS)
    hits = sum(1 for p in pitches if p.events and p.events in HIT_EVENTS)
    doubles = sum(1 for p in pitches if p.events == "double")
    triples = sum(1 for p in pitches if p.events == "triple")
    home_runs = sum(1 for p in pitches if p.events == "home_run")
    walks = sum(1 for p in pitches if p.events and p.events in ("walk", "intent_walk"))
    strikeouts = sum(1 for p in pitches if p.events and "strikeout" in p.events)
    hbp = sum(1 for p in pitches if p.events == "hit_by_pitch")
    sac_fly = sum(1 for p in pitches if p.events and "sac_fly" in p.events)

    ba = _safe_div(hits, ab)
    obp_num = hits + walks + hbp
    obp_den = ab + walks + hbp + sac_fly
    obp = _safe_div(obp_num, obp_den)
    total_bases = hits + doubles + 2 * triples + 3 * home_runs
    slg = _safe_div(total_bases, ab)
    ops = round(obp + slg, 3)

    # ── Statcast quality-of-contact ──────────────────────────────────
    evs = [p.launch_speed for p in pitches if p.launch_speed is not None]
    las = [p.launch_angle for p in pitches if p.launch_angle is not None]
    batted_balls = [p for p in pitches if p.launch_speed is not None]

    avg_ev = round(np.mean(evs), 1) if evs else None
    max_ev = round(max(evs), 1) if evs else None
    p90_ev = round(float(np.percentile(evs, 90)), 1) if evs else None
    hard_hit_count = sum(1 for e in evs if e >= 95.0)
    hard_hit_rate = _safe_div(hard_hit_count, len(evs)) if evs else None
    barrel_count = sum(1 for p in batted_balls if p.barrel)
    barrel_rate = _safe_div(barrel_count, len(batted_balls)) if batted_balls else None

    avg_la = round(np.mean(las), 1) if las else None
    median_la = round(float(np.median(las)), 1) if las else None
    std_la = round(float(np.std(las)), 1) if las else None
    sweet_spot_count = sum(1 for la in las if 8.0 <= la <= 32.0)
    sweet_spot_rate = _safe_div(sweet_spot_count, len(las)) if las else None

    # Expected stats
    xbas = [p.estimated_ba_using_speedangle for p in pitches if p.estimated_ba_using_speedangle is not None]
    xwobas = [p.estimated_woba_using_speedangle for p in pitches if p.estimated_woba_using_speedangle is not None]
    xba = round(np.mean(xbas), 3) if xbas else None
    xwoba = round(np.mean(xwobas), 3) if xwobas else None
    # xSLG approximation: use xwOBA * 1.15 ratio
    xslg = round(xwoba * 1.15, 3) if xwoba else None

    # ── Splits ───────────────────────────────────────────────────────
    splits_vs_hand = _compute_splits(pitches, lambda p: f"vs_{p.p_throws}" if p.p_throws else None)
    splits_home_away = _compute_splits(
        pitches,
        lambda p: "home" if (p.inning_topbot == "Bot") else "away" if p.inning_topbot else None
    )
    splits_by_count = _compute_splits(pitches, lambda p: p.count_str if p.count_str else None)

    def pitch_type_bucket(p):
        pt = (p.pitch_type or "").upper()
        if pt in ("FF", "SI", "FC", "FA"):
            return "fastball"
        elif pt in ("SL", "CU", "KC", "ST", "SV"):
            return "breaking"
        elif pt in ("CH", "FS", "SC", "KN"):
            return "offspeed"
        return None

    splits_by_pitch_type = _compute_splits(pitches, pitch_type_bucket)

    # ── Upsert ───────────────────────────────────────────────────────
    existing = (
        session.query(BatterSeasonStats)
        .filter_by(batter_id=batter_id, season=season)
        .first()
    )
    if existing:
        stats = existing
    else:
        stats = BatterSeasonStats(batter_id=batter_id, season=season)
        session.add(stats)

    stats.pa = pa
    stats.ab = ab
    stats.hits = hits
    stats.doubles = doubles
    stats.triples = triples
    stats.home_runs = home_runs
    stats.walks = walks
    stats.strikeouts = strikeouts
    stats.hbp = hbp
    stats.sac_fly = sac_fly
    stats.ba = ba
    stats.obp = obp
    stats.slg = slg
    stats.ops = ops
    stats.avg_launch_speed = avg_ev
    stats.max_launch_speed = max_ev
    stats.p90_launch_speed = p90_ev
    stats.hard_hit_rate = hard_hit_rate
    stats.barrel_rate = barrel_rate
    stats.avg_launch_angle = avg_la
    stats.median_launch_angle = median_la
    stats.std_launch_angle = std_la
    stats.sweet_spot_rate = sweet_spot_rate
    stats.xba = xba
    stats.xslg = xslg
    stats.xwoba = xwoba
    stats.total_batted_balls = len(batted_balls)
    stats.total_barrels = barrel_count
    stats.splits_vs_hand = splits_vs_hand
    stats.splits_home_away = splits_home_away
    stats.splits_by_count = splits_by_count
    stats.splits_by_pitch_type = splits_by_pitch_type

    return stats


def rebuild_aggregates(season: int):
    """Rebuild all batter season aggregates."""
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()

    batter_ids = [
        r[0] for r in session.query(PitchEvent.batter_id)
        .filter(PitchEvent.season == season)
        .distinct()
        .all()
    ]
    print(f"Rebuilding aggregates for {len(batter_ids)} batters, season {season}")

    for i, bid in enumerate(batter_ids):
        rebuild_for_batter(session, bid, season)
        if (i + 1) % 50 == 0:
            session.commit()
            print(f"  Processed {i + 1}/{len(batter_ids)}")

    session.commit()
    session.close()
    print(f"✓ Aggregates rebuilt for {len(batter_ids)} batters")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--season", type=int, default=2024)
    args = parser.parse_args()
    rebuild_aggregates(args.season)
