"""
BarrelVision API — FastAPI application.

Exposes endpoints for batter data, pitch events, visuals, and props.
"""

import math
from datetime import date, timedelta
from typing import Optional, List

import numpy as np
from fastapi import FastAPI, Depends, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, desc, asc, or_, and_, case
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db, Base, engine
from app.models import (
    Batter, PitchEvent, BatterSeasonStats,
    BatterProp, BatterPropProjection,
)
from app.schemas import (
    BatterListItem, BatterSummary, PitchEventItem,
    VisualsResponse, HistogramBin, HeatmapCell,
    PropItem, PropProjectionItem, PropEdgeItem,
    PaginatedResponse,
)

settings = get_settings()

# Create tables on startup
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="BarrelVision API",
    description="MLB Statcast batter analytics and prop projections",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Batters ───────────────────────────────────────────────────────────

@app.get("/api/batters", response_model=PaginatedResponse)
def list_batters(
    name: Optional[str] = None,
    team: Optional[str] = None,
    bats: Optional[str] = None,
    min_pa: int = 0,
    season: int = Query(default=2025),
    sort: str = Query(default="xwoba", description="Sort key"),
    order: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    min_ev: Optional[float] = None,
    min_barrel: Optional[float] = None,
    min_xwoba: Optional[float] = None,
    db: Session = Depends(get_db),
):
    """List all batters with season stats. Paginated, sortable, filterable."""
    q = (
        db.query(Batter, BatterSeasonStats)
        .outerjoin(BatterSeasonStats, and_(
            Batter.batter_id == BatterSeasonStats.batter_id,
            BatterSeasonStats.season == season,
        ))
    )

    if name:
        q = q.filter(Batter.full_name.ilike(f"%{name}%"))
    if team:
        q = q.filter(Batter.team == team.upper())
    if bats:
        q = q.filter(Batter.bats == bats.upper())
    if min_pa > 0:
        q = q.filter(BatterSeasonStats.pa >= min_pa)
    if min_ev is not None:
        q = q.filter(BatterSeasonStats.avg_launch_speed >= min_ev)
    if min_barrel is not None:
        q = q.filter(BatterSeasonStats.barrel_rate >= min_barrel)
    if min_xwoba is not None:
        q = q.filter(BatterSeasonStats.xwoba >= min_xwoba)

    # Sort
    sort_map = {
        "name": Batter.full_name,
        "team": Batter.team,
        "pa": BatterSeasonStats.pa,
        "ba": BatterSeasonStats.ba,
        "obp": BatterSeasonStats.obp,
        "slg": BatterSeasonStats.slg,
        "ops": BatterSeasonStats.ops,
        "hr": BatterSeasonStats.home_runs,
        "avg_ev": BatterSeasonStats.avg_launch_speed,
        "hard_hit": BatterSeasonStats.hard_hit_rate,
        "barrel": BatterSeasonStats.barrel_rate,
        "xwoba": BatterSeasonStats.xwoba,
        "sweet_spot": BatterSeasonStats.sweet_spot_rate,
    }
    sort_col = sort_map.get(sort, BatterSeasonStats.xwoba)
    order_fn = desc if order == "desc" else asc
    q = q.order_by(order_fn(sort_col).nullslast())

    total = q.count()
    total_pages = max(1, math.ceil(total / page_size))
    results = q.offset((page - 1) * page_size).limit(page_size).all()

    items = []
    for batter, stats in results:
        item = BatterListItem(
            batter_id=batter.batter_id,
            full_name=batter.full_name,
            team=batter.team,
            position=batter.position,
            bats=batter.bats,
            headshot_url=batter.headshot_url,
            pa=stats.pa if stats else None,
            ba=stats.ba if stats else None,
            obp=stats.obp if stats else None,
            slg=stats.slg if stats else None,
            ops=stats.ops if stats else None,
            home_runs=stats.home_runs if stats else None,
            avg_launch_speed=stats.avg_launch_speed if stats else None,
            hard_hit_rate=stats.hard_hit_rate if stats else None,
            barrel_rate=stats.barrel_rate if stats else None,
            xwoba=stats.xwoba if stats else None,
            sweet_spot_rate=stats.sweet_spot_rate if stats else None,
        )
        items.append(item)

    return PaginatedResponse(
        items=[i.model_dump() for i in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@app.get("/api/batters/{batter_id}/summary", response_model=BatterSummary)
def batter_summary(
    batter_id: int,
    season: int = Query(default=2025),
    db: Session = Depends(get_db),
):
    """Full season summary for a batter: traditional + Statcast + splits."""
    batter = db.query(Batter).filter_by(batter_id=batter_id).first()
    if not batter:
        raise HTTPException(404, "Batter not found")

    stats = (
        db.query(BatterSeasonStats)
        .filter_by(batter_id=batter_id, season=season)
        .first()
    )

    # Get prop projections
    projections = (
        db.query(BatterPropProjection)
        .filter_by(batter_id=batter_id)
        .order_by(desc(BatterPropProjection.game_date))
        .limit(1)
        .all()
    )

    proj_items = [
        PropProjectionItem(
            batter_id=p.batter_id,
            game_date=p.game_date,
            expected_hits=p.expected_hits,
            expected_total_bases=p.expected_total_bases,
            hr_prob=p.hr_prob,
            k_prob=p.k_prob,
        ) for p in projections
    ]

    return BatterSummary(
        batter_id=batter.batter_id,
        full_name=batter.full_name,
        team=batter.team,
        position=batter.position,
        bats=batter.bats,
        headshot_url=batter.headshot_url,
        pa=stats.pa if stats else 0,
        ab=stats.ab if stats else 0,
        hits=stats.hits if stats else 0,
        doubles=stats.doubles if stats else 0,
        triples=stats.triples if stats else 0,
        home_runs=stats.home_runs if stats else 0,
        rbi=stats.rbi if stats else 0,
        walks=stats.walks if stats else 0,
        strikeouts=stats.strikeouts if stats else 0,
        ba=stats.ba if stats else 0.0,
        obp=stats.obp if stats else 0.0,
        slg=stats.slg if stats else 0.0,
        ops=stats.ops if stats else 0.0,
        avg_launch_speed=stats.avg_launch_speed if stats else None,
        max_launch_speed=stats.max_launch_speed if stats else None,
        p90_launch_speed=stats.p90_launch_speed if stats else None,
        hard_hit_rate=stats.hard_hit_rate if stats else None,
        barrel_rate=stats.barrel_rate if stats else None,
        avg_launch_angle=stats.avg_launch_angle if stats else None,
        sweet_spot_rate=stats.sweet_spot_rate if stats else None,
        xba=stats.xba if stats else None,
        xslg=stats.xslg if stats else None,
        xwoba=stats.xwoba if stats else None,
        splits_vs_hand=stats.splits_vs_hand if stats else None,
        splits_home_away=stats.splits_home_away if stats else None,
        splits_by_count=stats.splits_by_count if stats else None,
        splits_by_pitch_type=stats.splits_by_pitch_type if stats else None,
        prop_projections=proj_items if proj_items else None,
    )


@app.get("/api/batters/{batter_id}/pitches")
def batter_pitches(
    batter_id: int,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    pitch_type: Optional[str] = None,
    count: Optional[str] = None,
    events: Optional[str] = None,
    home_away: Optional[str] = None,
    season: int = Query(default=2025),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    """Pitch-level records for a batter. Filterable and paginated."""
    q = (
        db.query(PitchEvent)
        .filter(PitchEvent.batter_id == batter_id, PitchEvent.season == season)
    )

    if start_date:
        q = q.filter(PitchEvent.game_date >= date.fromisoformat(start_date))
    if end_date:
        q = q.filter(PitchEvent.game_date <= date.fromisoformat(end_date))
    if pitch_type:
        types = [t.strip().upper() for t in pitch_type.split(",")]
        q = q.filter(PitchEvent.pitch_type.in_(types))
    if count:
        q = q.filter(PitchEvent.count_str == count)
    if events:
        event_list = [e.strip() for e in events.split(",")]
        q = q.filter(PitchEvent.events.in_(event_list))
    if home_away == "home":
        q = q.filter(PitchEvent.inning_topbot == "Bot")
    elif home_away == "away":
        q = q.filter(PitchEvent.inning_topbot == "Top")

    q = q.order_by(desc(PitchEvent.game_date), PitchEvent.at_bat_number, PitchEvent.pitch_number)

    total = q.count()
    total_pages = max(1, math.ceil(total / page_size))
    results = q.offset((page - 1) * page_size).limit(page_size).all()

    items = [PitchEventItem.model_validate(r).model_dump() for r in results]

    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


# ── Visuals ───────────────────────────────────────────────────────────

@app.get("/api/batters/{batter_id}/visuals", response_model=VisualsResponse)
def batter_visuals(
    batter_id: int,
    season: int = Query(default=2025),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    stand: Optional[str] = None,
    p_throws: Optional[str] = None,
    home_away: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Pre-binned data for front-end charts: histograms, scatter, heatmaps."""
    q = db.query(PitchEvent).filter(
        PitchEvent.batter_id == batter_id,
        PitchEvent.season == season,
    )

    if start_date:
        q = q.filter(PitchEvent.game_date >= date.fromisoformat(start_date))
    if end_date:
        q = q.filter(PitchEvent.game_date <= date.fromisoformat(end_date))
    if stand:
        q = q.filter(PitchEvent.stand == stand.upper())
    if p_throws:
        q = q.filter(PitchEvent.p_throws == p_throws.upper())
    if home_away == "home":
        q = q.filter(PitchEvent.inning_topbot == "Bot")
    elif home_away == "away":
        q = q.filter(PitchEvent.inning_topbot == "Top")

    pitches = q.all()

    # Exit velocity distribution
    evs = [p.launch_speed for p in pitches if p.launch_speed is not None]
    ev_hist = _histogram(evs, bin_width=3, range_min=50, range_max=120)

    # Launch angle distribution
    las = [p.launch_angle for p in pitches if p.launch_angle is not None]
    la_hist = _histogram(las, bin_width=5, range_min=-30, range_max=60)

    # EV by count
    ev_by_count = {}
    for p in pitches:
        if p.launch_speed is not None and p.count_str:
            ev_by_count.setdefault(p.count_str, []).append(p.launch_speed)
    ev_by_count = {k: round(np.mean(v), 1) for k, v in ev_by_count.items()}

    # EV by pitch type bucket
    ev_by_pitch = {}
    for p in pitches:
        if p.launch_speed is not None and p.pitch_type:
            bucket = _pitch_type_bucket(p.pitch_type)
            if bucket:
                ev_by_pitch.setdefault(bucket, []).append(p.launch_speed)
    ev_by_pitch = {k: round(np.mean(v), 1) for k, v in ev_by_pitch.items()}

    # Spray chart data (enhanced with distance and hard_hit)
    spray_data = []
    for p in pitches:
        if p.hc_x is not None and p.hc_y is not None:
            is_hard = p.launch_speed is not None and p.launch_speed >= 95
            spray_data.append({
                "x": p.hc_x,
                "y": p.hc_y,
                "ev": p.launch_speed,
                "la": p.launch_angle,
                "event": p.events or "",
                "barrel": p.barrel,
                "distance": p.hit_distance_sc,
                "is_hard_hit": is_hard,
            })

    # Contact heatmap (grid the field)
    heatmap = _build_contact_heatmap(spray_data)

    # EV vs LA scatter
    scatter = []
    for p in pitches:
        if p.launch_speed is not None and p.launch_angle is not None:
            scatter.append({
                "ev": p.launch_speed,
                "la": p.launch_angle,
                "event": p.events or "",
                "barrel": p.barrel,
            })

    # Outcome rates by count
    outcome_by_count = _outcome_rates_by_count(pitches)

    # Count map: 4x3 grid (balls 0-3, strikes 0-2) with BA/xwOBA per cell
    count_map = _build_count_map(pitches)

    # Pitch type stats: avg_ev and xwoba per pitch-type category
    pitchtype_stats = _build_pitchtype_stats(pitches)

    return VisualsResponse(
        ev_distribution=ev_hist,
        la_distribution=la_hist,
        ev_by_count=ev_by_count,
        ev_by_pitch_type=ev_by_pitch,
        spray_chart=spray_data[:2000],
        contact_heatmap=heatmap,
        ev_la_scatter=scatter[:2000],
        outcome_rates_by_count=outcome_by_count,
        count_map=count_map,
        pitchtype_stats=pitchtype_stats,
    )


def _histogram(values: list, bin_width: float, range_min: float, range_max: float) -> list[HistogramBin]:
    if not values:
        return []
    bins = []
    current = range_min
    while current < range_max:
        count = sum(1 for v in values if current <= v < current + bin_width)
        bins.append(HistogramBin(bin_start=current, bin_end=current + bin_width, count=count))
        current += bin_width
    return bins


def _pitch_type_bucket(pt: str) -> str | None:
    pt = pt.upper()
    if pt in ("FF", "SI", "FC", "FA"):
        return "Fastball"
    elif pt in ("SL", "CU", "KC", "ST", "SV"):
        return "Breaking"
    elif pt in ("CH", "FS", "SC", "KN"):
        return "Offspeed"
    return None


def _build_contact_heatmap(spray_data: list) -> list[HeatmapCell]:
    """Build a grid heatmap from spray chart data."""
    if not spray_data:
        return []
    grid_size = 15
    cells = {}
    for d in spray_data:
        gx = int(d["x"] / grid_size) * grid_size
        gy = int(d["y"] / grid_size) * grid_size
        key = (gx, gy)
        cells[key] = cells.get(key, 0) + 1
    return [
        HeatmapCell(x=k[0], y=k[1], value=v)
        for k, v in cells.items()
    ]


def _outcome_rates_by_count(pitches) -> dict:
    """Compute BA, xwOBA, K%, BB% by count."""
    from scripts.rebuild_aggregates import HIT_EVENTS, AB_EVENTS, PA_EVENTS
    by_count = {}
    for p in pitches:
        if not p.count_str or not p.events:
            continue
        c = p.count_str
        if c not in by_count:
            by_count[c] = {"pa": 0, "ab": 0, "h": 0, "so": 0, "bb": 0, "xwoba_sum": 0, "xwoba_n": 0}
        s = by_count[c]
        if p.events in PA_EVENTS:
            s["pa"] += 1
        if p.events in AB_EVENTS:
            s["ab"] += 1
        if p.events in HIT_EVENTS:
            s["h"] += 1
        if "strikeout" in p.events:
            s["so"] += 1
        if p.events in ("walk", "intent_walk"):
            s["bb"] += 1
        if p.estimated_woba_using_speedangle is not None:
            s["xwoba_sum"] += p.estimated_woba_using_speedangle
            s["xwoba_n"] += 1

    result = {}
    for c, s in by_count.items():
        result[c] = {
            "ba": round(s["h"] / s["ab"], 3) if s["ab"] > 0 else 0,
            "k_rate": round(s["so"] / s["pa"], 3) if s["pa"] > 0 else 0,
            "bb_rate": round(s["bb"] / s["pa"], 3) if s["pa"] > 0 else 0,
            "xwoba": round(s["xwoba_sum"] / s["xwoba_n"], 3) if s["xwoba_n"] > 0 else 0,
            "pa": s["pa"],
        }
    return result


def _build_count_map(pitches) -> list:
    """Build 4x3 count map grid (balls 0-3, strikes 0-2) with BA/xwOBA."""
    from scripts.rebuild_aggregates import HIT_EVENTS, AB_EVENTS, PA_EVENTS
    grid = {}
    for b in range(4):
        for s in range(3):
            grid[(b, s)] = {"pa": 0, "ab": 0, "h": 0, "xwoba_sum": 0, "xwoba_n": 0}

    for p in pitches:
        if p.balls is None or p.strikes is None or not p.events:
            continue
        key = (min(p.balls, 3), min(p.strikes, 2))
        if key not in grid:
            continue
        g = grid[key]
        if p.events in PA_EVENTS:
            g["pa"] += 1
        if p.events in AB_EVENTS:
            g["ab"] += 1
        if p.events in HIT_EVENTS:
            g["h"] += 1
        if p.estimated_woba_using_speedangle is not None:
            g["xwoba_sum"] += p.estimated_woba_using_speedangle
            g["xwoba_n"] += 1

    result = []
    for (b, s), g in grid.items():
        result.append({
            "balls": b, "strikes": s,
            "ba": round(g["h"] / g["ab"], 3) if g["ab"] > 0 else 0,
            "xwoba": round(g["xwoba_sum"] / g["xwoba_n"], 3) if g["xwoba_n"] > 0 else 0,
            "pa": g["pa"],
        })
    return result


def _build_pitchtype_stats(pitches) -> list:
    """Compute avg EV and xwOBA per pitch-type category."""
    buckets = {}
    for p in pitches:
        if not p.pitch_type:
            continue
        cat = _pitch_type_bucket(p.pitch_type)
        if not cat:
            continue
        if cat not in buckets:
            buckets[cat] = {"evs": [], "xwoba_sum": 0, "xwoba_n": 0, "count": 0}
        buckets[cat]["count"] += 1
        if p.launch_speed is not None:
            buckets[cat]["evs"].append(p.launch_speed)
        if p.estimated_woba_using_speedangle is not None:
            buckets[cat]["xwoba_sum"] += p.estimated_woba_using_speedangle
            buckets[cat]["xwoba_n"] += 1

    result = []
    for cat, b in buckets.items():
        result.append({
            "category": cat,
            "avg_ev": round(np.mean(b["evs"]), 1) if b["evs"] else None,
            "xwoba": round(b["xwoba_sum"] / b["xwoba_n"], 3) if b["xwoba_n"] > 0 else 0,
            "count": b["count"],
        })
    return result


# ── Comparison ────────────────────────────────────────────────────────

@app.get("/api/batters/compare")
def compare_batters(
    ids: str = Query(..., description="Comma-separated batter IDs (max 3)"),
    season: int = Query(default=2025),
    db: Session = Depends(get_db),
):
    """Compare up to 3 batters with metrics and percentiles."""
    batter_ids = [int(x.strip()) for x in ids.split(",") if x.strip()][:3]
    if not batter_ids:
        raise HTTPException(400, "Provide at least one batter ID")

    all_stats = (
        db.query(BatterSeasonStats)
        .filter(BatterSeasonStats.season == season, BatterSeasonStats.pa >= 50)
        .all()
    )

    def pct_rank(values, val):
        if val is None or not values:
            return None
        valid = [v for v in values if v is not None]
        if not valid:
            return None
        below = sum(1 for v in valid if v < val)
        return round(below / len(valid), 2)

    all_avg_ev = [s.avg_launch_speed for s in all_stats if s.avg_launch_speed]
    all_hhr = [s.hard_hit_rate for s in all_stats if s.hard_hit_rate]
    all_br = [s.barrel_rate for s in all_stats if s.barrel_rate]
    all_xwoba = [s.xwoba for s in all_stats if s.xwoba]
    all_k = [s.strikeouts / s.pa for s in all_stats if s.pa and s.pa > 0]
    all_bb = [s.walks / s.pa for s in all_stats if s.pa and s.pa > 0]

    results = []
    for bid in batter_ids:
        batter = db.query(Batter).filter_by(batter_id=bid).first()
        stats = db.query(BatterSeasonStats).filter_by(batter_id=bid, season=season).first()
        if not batter or not stats:
            continue

        k_rate = stats.strikeouts / stats.pa if stats.pa and stats.pa > 0 else None
        bb_rate = stats.walks / stats.pa if stats.pa and stats.pa > 0 else None

        pitches = (
            db.query(PitchEvent)
            .filter(PitchEvent.batter_id == bid, PitchEvent.season == season)
            .all()
        )
        evs = [p.launch_speed for p in pitches if p.launch_speed is not None]
        las = [p.launch_angle for p in pitches if p.launch_angle is not None]

        results.append({
            "batter_id": bid,
            "name": batter.full_name,
            "team": batter.team,
            "position": batter.position,
            "season": season,
            "metrics": {
                "avg": stats.ba, "obp": stats.obp, "slg": stats.slg, "ops": stats.ops,
                "avg_ev": stats.avg_launch_speed, "max_ev": stats.max_launch_speed,
                "p90_ev": stats.p90_launch_speed, "hard_hit_rate": stats.hard_hit_rate,
                "barrel_rate": stats.barrel_rate, "xwoba": stats.xwoba,
                "k_rate": round(k_rate, 3) if k_rate else None,
                "bb_rate": round(bb_rate, 3) if bb_rate else None,
            },
            "percentiles": {
                "avg_ev": pct_rank(all_avg_ev, stats.avg_launch_speed),
                "hard_hit_rate": pct_rank(all_hhr, stats.hard_hit_rate),
                "barrel_rate": pct_rank(all_br, stats.barrel_rate),
                "xwoba": pct_rank(all_xwoba, stats.xwoba),
                "k_rate": round(1.0 - pct_rank(all_k, k_rate), 2) if pct_rank(all_k, k_rate) is not None else None,
                "bb_rate": pct_rank(all_bb, bb_rate),
            },
            "ev_distribution": _histogram(evs, bin_width=3, range_min=50, range_max=120),
            "la_distribution": _histogram(las, bin_width=5, range_min=-30, range_max=60),
        })

    return results


# ── Game Timeline ─────────────────────────────────────────────────────

@app.get("/api/batters/{batter_id}/games")
def batter_games(
    batter_id: int,
    season: int = Query(default=2025),
    last_n: int = Query(default=10, ge=1, le=162),
    db: Session = Depends(get_db),
):
    """Game-by-game timeline with PA-level detail."""
    from scripts.rebuild_aggregates import PA_EVENTS
    from collections import OrderedDict

    pitches = (
        db.query(PitchEvent)
        .filter(
            PitchEvent.batter_id == batter_id,
            PitchEvent.season == season,
        )
        .order_by(PitchEvent.game_date, PitchEvent.at_bat_number, PitchEvent.pitch_number)
        .all()
    )

    games = OrderedDict()
    for p in pitches:
        gd = str(p.game_date)
        if gd not in games:
            opp = p.away_team if p.inning_topbot == "Bot" else p.home_team
            games[gd] = {"game_date": gd, "opponent": opp or "UNK", "plate_appearances": {}}
        ab_key = p.at_bat_number
        if ab_key not in games[gd]["plate_appearances"]:
            games[gd]["plate_appearances"][ab_key] = {
                "at_bat_number": ab_key, "inning": p.inning,
                "result": None, "ev": None, "la": None, "pitches": 0, "count_sequence": [],
            }
        pa = games[gd]["plate_appearances"][ab_key]
        pa["pitches"] += 1
        if p.count_str:
            pa["count_sequence"].append(p.count_str)
        if p.events and p.events in PA_EVENTS:
            pa["result"] = p.events.replace("_", " ").title()
            pa["ev"] = p.launch_speed
            pa["la"] = p.launch_angle

    game_list = []
    for gd, g in games.items():
        pas = sorted(g["plate_appearances"].values(), key=lambda x: x["at_bat_number"])
        pas = [pa for pa in pas if pa["result"]]
        if pas:
            game_list.append({"game_date": g["game_date"], "opponent": g["opponent"], "plate_appearances": pas})

    return game_list[-last_n:]


# ── Rolling Form ──────────────────────────────────────────────────────

@app.get("/api/batters/{batter_id}/rolling")
def batter_rolling(
    batter_id: int,
    window: int = Query(default=7, description="Rolling window in games"),
    season: int = Query(default=2025),
    db: Session = Depends(get_db),
):
    """Rolling window metrics for hot-streak charts."""
    from scripts.rebuild_aggregates import PA_EVENTS, HIT_EVENTS
    from collections import OrderedDict

    pitches = (
        db.query(PitchEvent)
        .filter(PitchEvent.batter_id == batter_id, PitchEvent.season == season)
        .order_by(PitchEvent.game_date, PitchEvent.at_bat_number)
        .all()
    )

    games_data = OrderedDict()
    for p in pitches:
        gd = str(p.game_date)
        if gd not in games_data:
            games_data[gd] = []
        games_data[gd].append(p)

    game_metrics = []
    for gd, gp in games_data.items():
        pa = sum(1 for p in gp if p.events and p.events in PA_EVENTS)
        hits = sum(1 for p in gp if p.events and p.events in HIT_EVENTS)
        evs = [p.launch_speed for p in gp if p.launch_speed is not None]
        barrels = sum(1 for p in gp if p.barrel)
        batted = len(evs)
        xwoba_vals = [p.estimated_woba_using_speedangle for p in gp if p.estimated_woba_using_speedangle is not None]

        game_metrics.append({
            "date": gd, "pa": pa, "hits": hits,
            "avg_ev": round(np.mean(evs), 1) if evs else None,
            "barrels": barrels, "batted_balls": batted,
            "xwoba": round(np.mean(xwoba_vals), 3) if xwoba_vals else None,
        })

    rolling_data = []
    for i in range(window - 1, len(game_metrics)):
        w = game_metrics[i - window + 1: i + 1]
        total_pa = sum(g["pa"] for g in w)
        total_hits = sum(g["hits"] for g in w)
        total_barrels = sum(g["barrels"] for g in w)
        total_batted = sum(g["batted_balls"] for g in w)
        evs = [g["avg_ev"] for g in w if g["avg_ev"] is not None]
        xwobas = [g["xwoba"] for g in w if g["xwoba"] is not None]

        rolling_data.append({
            "date": w[-1]["date"], "window_start": w[0]["date"],
            "pa": total_pa,
            "avg_ev": round(np.mean(evs), 1) if evs else None,
            "barrel_rate": round(total_barrels / total_batted, 3) if total_batted > 0 else None,
            "xwoba": round(np.mean(xwobas), 3) if xwobas else None,
            "ba": round(total_hits / total_pa, 3) if total_pa > 0 else None,
        })

    return {"window": window, "data": rolling_data}


# ── Batted Ball Profile (What-If) ────────────────────────────────────

@app.get("/api/batters/{batter_id}/batted-ball-profile")
def batted_ball_profile(
    batter_id: int,
    season: int = Query(default=2025),
    db: Session = Depends(get_db),
):
    """Batted ball profile for what-if sandbox."""
    pitches = (
        db.query(PitchEvent)
        .filter(
            PitchEvent.batter_id == batter_id,
            PitchEvent.season == season,
            PitchEvent.launch_speed.isnot(None),
            PitchEvent.launch_angle.isnot(None),
        )
        .all()
    )

    if not pitches:
        return {"pull_rate": 0, "center_rate": 0, "oppo_rate": 0,
                "gb_rate": 0, "ld_rate": 0, "fb_rate": 0, "total_batted_balls": 0, "profile_outcomes": []}

    total = len(pitches)
    pull = center = oppo = gb = ld = fb = 0
    buckets = {}

    for p in pitches:
        angle = p.spray_angle
        if angle is None and p.hc_x is not None:
            angle = (p.hc_x - 125.42) * 0.75

        direction = "center"
        if angle is not None:
            if angle < -15:
                direction = "pull"
                pull += 1
            elif angle > 15:
                direction = "oppo"
                oppo += 1
            else:
                direction = "center"
                center += 1
        else:
            center += 1

        la = p.launch_angle or 0
        if la < 10:
            trajectory = "gb"; gb += 1
        elif la < 25:
            trajectory = "ld"; ld += 1
        else:
            trajectory = "fb"; fb += 1

        key = f"{direction}_{trajectory}"
        if key not in buckets:
            buckets[key] = {"count": 0, "xwoba_sum": 0, "xwoba_n": 0, "hr": 0}
        buckets[key]["count"] += 1
        if p.estimated_woba_using_speedangle is not None:
            buckets[key]["xwoba_sum"] += p.estimated_woba_using_speedangle
            buckets[key]["xwoba_n"] += 1
        if p.events == "home_run":
            buckets[key]["hr"] += 1

    profile_outcomes = []
    for key, b in buckets.items():
        profile_outcomes.append({
            "type": key, "pa_share": round(b["count"] / total, 3), "count": b["count"],
            "xwoba": round(b["xwoba_sum"] / b["xwoba_n"], 3) if b["xwoba_n"] > 0 else 0,
            "hr_rate": round(b["hr"] / b["count"], 3) if b["count"] > 0 else 0,
        })

    return {
        "pull_rate": round(pull / total, 3), "center_rate": round(center / total, 3),
        "oppo_rate": round(oppo / total, 3), "gb_rate": round(gb / total, 3),
        "ld_rate": round(ld / total, 3), "fb_rate": round(fb / total, 3),
        "total_batted_balls": total, "profile_outcomes": profile_outcomes,
    }


# ── Props ─────────────────────────────────────────────────────────────

@app.get("/api/batters/{batter_id}/props")
def batter_props(
    batter_id: int,
    db: Session = Depends(get_db),
):
    """Current props and projections for a batter."""
    props = (
        db.query(BatterProp)
        .filter_by(batter_id=batter_id)
        .order_by(desc(BatterProp.game_date))
        .limit(20)
        .all()
    )
    projections = (
        db.query(BatterPropProjection)
        .filter_by(batter_id=batter_id)
        .order_by(desc(BatterPropProjection.game_date))
        .limit(5)
        .all()
    )

    # Compute edges per prop using projections
    proj_latest = projections[0] if projections else None
    prop_items = []
    for p in props:
        item = PropItem.model_validate(p).model_dump()
        # Add computed edge fields
        projected_value = None
        if proj_latest:
            if p.market == "Hits":
                projected_value = proj_latest.expected_hits
            elif p.market == "Total Bases":
                projected_value = proj_latest.expected_total_bases
            elif p.market == "Home Runs":
                projected_value = proj_latest.hr_prob
            elif p.market == "Strikeouts":
                projected_value = proj_latest.k_prob
        item["projected_value"] = projected_value
        item["edge"] = round(projected_value - p.line, 2) if projected_value is not None else None
        item["implied_prob_over"] = round(_implied_prob(p.odds_over), 4) if p.odds_over else None
        item["implied_prob_under"] = round(_implied_prob(p.odds_under), 4) if p.odds_under else None
        prop_items.append(item)

    return {
        "props": prop_items,
        "projections": [PropProjectionItem.model_validate(p).model_dump() for p in projections],
    }


@app.get("/api/props/today")
def props_today(
    market: Optional[str] = None,
    team: Optional[str] = None,
    min_edge: Optional[float] = None,
    db: Session = Depends(get_db),
):
    """All hitters with props for today, including projected edge."""
    today = date.today()

    q = (
        db.query(BatterProp, BatterPropProjection, Batter)
        .join(Batter, Batter.batter_id == BatterProp.batter_id)
        .outerjoin(BatterPropProjection, and_(
            BatterPropProjection.batter_id == BatterProp.batter_id,
            BatterPropProjection.game_date == BatterProp.game_date,
        ))
        .filter(BatterProp.game_date >= today - timedelta(days=1))
    )

    if market:
        q = q.filter(BatterProp.market == market)
    if team:
        q = q.filter(Batter.team == team.upper())

    results = q.all()

    edges = []
    for prop, proj, batter in results:
        projected_value = None
        if proj:
            if prop.market == "Hits":
                projected_value = proj.expected_hits
            elif prop.market == "Total Bases":
                projected_value = proj.expected_total_bases
            elif prop.market == "Home Runs":
                projected_value = proj.hr_prob
            elif prop.market == "Strikeouts":
                projected_value = proj.k_prob

        edge = round(projected_value - prop.line, 2) if projected_value is not None else None

        # Implied probabilities from American odds
        implied_over = _implied_prob(prop.odds_over) if prop.odds_over else None
        implied_under = _implied_prob(prop.odds_under) if prop.odds_under else None

        # Edge over/under: model_prob - implied_prob
        edge_over = None
        edge_under = None
        if projected_value is not None and prop.line is not None:
            # Simple: estimate model over prob using projected vs line
            model_over = min(max(0.5 + (projected_value - prop.line) * 0.3, 0.05), 0.95)
            model_under = 1.0 - model_over
            if implied_over is not None:
                edge_over = round(model_over - implied_over, 4)
            if implied_under is not None:
                edge_under = round(model_under - implied_under, 4)

        if min_edge is not None and (edge is None or edge < min_edge):
            continue

        edges.append(PropEdgeItem(
            batter_id=batter.batter_id,
            full_name=batter.full_name,
            team=batter.team,
            market=prop.market,
            line=prop.line,
            odds_over=prop.odds_over,
            odds_under=prop.odds_under,
            sportsbook=prop.sportsbook,
            projected_value=projected_value,
            edge=edge,
            implied_prob_over=round(implied_over, 4) if implied_over else None,
            implied_prob_under=round(implied_under, 4) if implied_under else None,
            edge_over=edge_over,
            edge_under=edge_under,
        ).model_dump())

    return edges


def _implied_prob(american_odds: int) -> float | None:
    """Convert American odds to implied probability."""
    if american_odds is None:
        return None
    if american_odds > 0:
        return 100.0 / (american_odds + 100.0)
    else:
        return abs(american_odds) / (abs(american_odds) + 100.0)


# ── Dashboard / league-wide ──────────────────────────────────────────

@app.get("/api/dashboard")
def dashboard(
    season: int = Query(default=2025),
    db: Session = Depends(get_db),
):
    """League-wide summary data for the dashboard."""
    stats = (
        db.query(BatterSeasonStats)
        .filter(BatterSeasonStats.season == season, BatterSeasonStats.pa >= 50)
        .all()
    )

    if not stats:
        return {
            "total_batters": 0,
            "avg_league_ev": None,
            "avg_league_barrel": None,
            "leaders": {},
            "ev_distribution": [],
            "la_distribution": [],
        }

    all_evs = [s.avg_launch_speed for s in stats if s.avg_launch_speed]
    all_barrels = [s.barrel_rate for s in stats if s.barrel_rate]

    # Leaders
    def top_n(key, n=10):
        sorted_stats = sorted(stats, key=lambda s: getattr(s, key) or 0, reverse=True)
        return [
            {
                "batter_id": s.batter_id,
                "value": getattr(s, key),
            }
            for s in sorted_stats[:n]
        ]

    # Get batter names for leaders
    batter_ids = list(set(s.batter_id for s in stats))
    batters = {b.batter_id: b for b in db.query(Batter).filter(Batter.batter_id.in_(batter_ids)).all()}

    def top_n_named(key, n=10):
        sorted_stats = sorted(stats, key=lambda s: getattr(s, key) or 0, reverse=True)
        return [
            {
                "batter_id": s.batter_id,
                "full_name": batters.get(s.batter_id, Batter(full_name="Unknown")).full_name,
                "team": batters.get(s.batter_id, Batter(team="")).team,
                "value": getattr(s, key),
            }
            for s in sorted_stats[:n]
        ]

    return {
        "total_batters": len(stats),
        "avg_league_ev": round(np.mean(all_evs), 1) if all_evs else None,
        "avg_league_barrel": round(np.mean(all_barrels), 3) if all_barrels else None,
        "leaders": {
            "avg_ev": top_n_named("avg_launch_speed"),
            "barrel_rate": top_n_named("barrel_rate"),
            "xwoba": top_n_named("xwoba"),
            "home_runs": top_n_named("home_runs"),
            "hard_hit_rate": top_n_named("hard_hit_rate"),
            "sweet_spot_rate": top_n_named("sweet_spot_rate"),
        },
        "ev_distribution": _histogram(all_evs, bin_width=1, range_min=80, range_max=100),
        "la_distribution": _histogram(
            [s.avg_launch_angle for s in stats if s.avg_launch_angle], bin_width=2, range_min=0, range_max=30
        ),
    }


@app.get("/api/teams")
def list_teams(db: Session = Depends(get_db)):
    """Distinct team abbreviations."""
    teams = db.query(Batter.team).distinct().filter(Batter.team.isnot(None)).order_by(Batter.team).all()
    return [t[0] for t in teams]


# ── Weather / Game Environment ───────────────────────────────────────

from datetime import datetime, timezone
from app.ballparks import get_ballpark_for_team, BALLPARKS
from app.weather import forecast_for_ballpark


def _stub_next_game_datetime() -> datetime:
    """Return a plausible next-game time (today at 7:05 PM local → UTC).
    In production, wire this to the MLB schedule API."""
    now = datetime.now(timezone.utc)
    # Stub: next game is today at 7:05 PM CT (00:05 UTC next day)
    game = now.replace(hour=0, minute=5, second=0, microsecond=0)
    if game <= now:
        game = game + timedelta(days=1)
    return game


@app.get("/api/teams/{team_abbr}/next-game-environment")
def team_game_environment(team_abbr: str):
    """Next game environment for a team: ballpark info, roof status, and weather."""
    park = get_ballpark_for_team(team_abbr.upper())
    if not park:
        raise HTTPException(404, f"Unknown team: {team_abbr}")

    game_dt = _stub_next_game_datetime()

    # Determine environment
    roof = park["roof_type"]
    if roof in ("dome", "retractable"):
        env_type = "roof"
        env_label = "Dome" if roof == "dome" else "Retractable Roof"
    else:
        env_type = "outdoor"
        env_label = "Outdoor"

    # Fetch weather for outdoor parks (and retractable — useful context)
    weather = None
    note = None
    if env_type == "outdoor" or roof == "retractable":
        weather = forecast_for_ballpark(park["lat"], park["lon"], game_dt)
        if weather is None:
            note = "Weather unavailable — NWS API did not respond"

    return {
        "team": team_abbr.upper(),
        "ballpark": {
            "name": park["name"],
            "roof_type": roof,
            "lat": park["lat"],
            "lon": park["lon"],
        },
        "game_datetime": game_dt.isoformat(),
        "environment": {
            "type": env_type,
            "label": env_label,
        },
        "weather": weather,
        "note": note,
    }


@app.get("/api/batters/{batter_id}/next-game-environment")
def batter_game_environment(batter_id: int, db: Session = Depends(get_db)):
    """Next game environment for a batter (delegates to their team)."""
    batter = db.query(Batter).filter_by(batter_id=batter_id).first()
    if not batter:
        raise HTTPException(404, "Batter not found")
    if not batter.team:
        raise HTTPException(404, "Batter has no team assigned")
    return team_game_environment(batter.team)


@app.get("/api/ballparks")
def list_ballparks():
    """Return all ballpark metadata for frontend reference."""
    return list(BALLPARKS.values())


@app.get("/api/health")
def health():
    return {"status": "ok", "version": "1.1.0"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
