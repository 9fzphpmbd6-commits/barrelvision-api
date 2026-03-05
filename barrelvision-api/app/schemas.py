"""Pydantic schemas for API request/response validation."""

from __future__ import annotations
from datetime import date
from typing import Optional, Any
from pydantic import BaseModel, Field


# ── Batter ────────────────────────────────────────────────────────────
class BatterListItem(BaseModel):
    batter_id: int
    full_name: str
    team: Optional[str] = None
    position: Optional[str] = None
    bats: Optional[str] = None
    headshot_url: Optional[str] = None
    # Inline season stats
    pa: Optional[int] = None
    ba: Optional[float] = None
    obp: Optional[float] = None
    slg: Optional[float] = None
    ops: Optional[float] = None
    home_runs: Optional[int] = None
    avg_launch_speed: Optional[float] = None
    hard_hit_rate: Optional[float] = None
    barrel_rate: Optional[float] = None
    xwoba: Optional[float] = None
    sweet_spot_rate: Optional[float] = None

    class Config:
        from_attributes = True


class BatterSummary(BaseModel):
    batter_id: int
    full_name: str
    team: Optional[str] = None
    position: Optional[str] = None
    bats: Optional[str] = None
    headshot_url: Optional[str] = None

    # Traditional
    pa: int = 0
    ab: int = 0
    hits: int = 0
    doubles: int = 0
    triples: int = 0
    home_runs: int = 0
    rbi: int = 0
    walks: int = 0
    strikeouts: int = 0
    ba: float = 0.0
    obp: float = 0.0
    slg: float = 0.0
    ops: float = 0.0

    # Statcast QoC
    avg_launch_speed: Optional[float] = None
    max_launch_speed: Optional[float] = None
    p90_launch_speed: Optional[float] = None
    hard_hit_rate: Optional[float] = None
    barrel_rate: Optional[float] = None
    avg_launch_angle: Optional[float] = None
    sweet_spot_rate: Optional[float] = None

    # Expected
    xba: Optional[float] = None
    xslg: Optional[float] = None
    xwoba: Optional[float] = None

    # Splits
    splits_vs_hand: Optional[Any] = None
    splits_home_away: Optional[Any] = None
    splits_by_count: Optional[Any] = None
    splits_by_pitch_type: Optional[Any] = None

    # Prop summary
    prop_projections: Optional[list[PropProjectionItem]] = None

    class Config:
        from_attributes = True


class PitchEventItem(BaseModel):
    id: int
    game_date: date
    pitcher_id: Optional[int] = None
    pitch_type: Optional[str] = None
    pitch_name: Optional[str] = None
    pitch_number: Optional[int] = None
    balls: Optional[int] = None
    strikes: Optional[int] = None
    count_str: Optional[str] = None
    inning: Optional[int] = None
    events: Optional[str] = None
    description: Optional[str] = None
    launch_speed: Optional[float] = None
    launch_angle: Optional[float] = None
    hc_x: Optional[float] = None
    hc_y: Optional[float] = None
    spray_angle: Optional[float] = None
    estimated_ba_using_speedangle: Optional[float] = None
    estimated_woba_using_speedangle: Optional[float] = None
    barrel: Optional[bool] = None
    stand: Optional[str] = None
    p_throws: Optional[str] = None
    home_team: Optional[str] = None
    away_team: Optional[str] = None

    class Config:
        from_attributes = True


# ── Visuals data ──────────────────────────────────────────────────────
class HistogramBin(BaseModel):
    bin_start: float
    bin_end: float
    count: int


class HeatmapCell(BaseModel):
    x: float
    y: float
    value: float
    label: Optional[str] = None


class VisualsResponse(BaseModel):
    ev_distribution: list[HistogramBin] = []
    la_distribution: list[HistogramBin] = []
    ev_by_count: dict[str, float] = {}
    ev_by_pitch_type: dict[str, float] = {}
    spray_chart: list[dict] = []
    contact_heatmap: list[HeatmapCell] = []
    ev_la_scatter: list[dict] = []
    outcome_rates_by_count: dict[str, dict] = {}
    count_map: list[dict] = []
    pitchtype_stats: list[dict] = []


# ── Props ─────────────────────────────────────────────────────────────
class PropItem(BaseModel):
    id: int
    batter_id: int
    game_date: date
    market: str
    line: float
    odds_over: Optional[int] = None
    odds_under: Optional[int] = None
    sportsbook: Optional[str] = None

    class Config:
        from_attributes = True


class PropProjectionItem(BaseModel):
    batter_id: int
    game_date: date
    expected_hits: Optional[float] = None
    expected_total_bases: Optional[float] = None
    hr_prob: Optional[float] = None
    k_prob: Optional[float] = None

    class Config:
        from_attributes = True


class PropEdgeItem(BaseModel):
    batter_id: int
    full_name: str
    team: Optional[str] = None
    market: str
    line: float
    odds_over: Optional[int] = None
    odds_under: Optional[int] = None
    sportsbook: Optional[str] = None
    projected_value: Optional[float] = None
    edge: Optional[float] = None  # projected - line
    implied_prob_over: Optional[float] = None
    implied_prob_under: Optional[float] = None
    edge_over: Optional[float] = None
    edge_under: Optional[float] = None


class PaginatedResponse(BaseModel):
    items: list[Any]
    total: int
    page: int
    page_size: int
    total_pages: int


# Resolve forward reference
BatterSummary.model_rebuild()
