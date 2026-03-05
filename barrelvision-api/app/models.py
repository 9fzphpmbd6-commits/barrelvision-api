"""SQLAlchemy ORM models for BarrelVision."""

from datetime import date, datetime
from sqlalchemy import (
    Column, Integer, Float, String, Date, DateTime, Text,
    Index, UniqueConstraint, Boolean, JSON,
)
from app.database import Base


class Batter(Base):
    __tablename__ = "batters"

    batter_id = Column(Integer, primary_key=True, doc="MLBAM player ID")
    full_name = Column(String(200), nullable=False, index=True)
    team = Column(String(10))
    bats = Column(String(1))          # L / R / S
    throws = Column(String(1))
    position = Column(String(5))
    birth_date = Column(Date, nullable=True)
    height = Column(String(10))
    weight = Column(Integer, nullable=True)
    headshot_url = Column(String(500), nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class PitchEvent(Base):
    __tablename__ = "pitch_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    game_date = Column(Date, nullable=False)
    game_pk = Column(Integer, nullable=True)
    batter_id = Column(Integer, nullable=False, index=True)
    pitcher_id = Column(Integer, nullable=True)
    pitch_type = Column(String(10))
    pitch_name = Column(String(50))
    pitch_number = Column(Integer, nullable=True)
    at_bat_number = Column(Integer, nullable=True)

    # Count & situation
    balls = Column(Integer)
    strikes = Column(Integer)
    outs_when_up = Column(Integer)
    inning = Column(Integer)
    inning_topbot = Column(String(5))
    count_str = Column(String(5))      # e.g. "1-2"
    on_1b = Column(Boolean, default=False)
    on_2b = Column(Boolean, default=False)
    on_3b = Column(Boolean, default=False)

    # Outcome
    description = Column(Text, nullable=True)
    events = Column(String(50), nullable=True)   # single, home_run, strikeout …
    type = Column(String(5), nullable=True)       # B, S, X

    # Batted ball / Statcast
    launch_speed = Column(Float, nullable=True)
    launch_angle = Column(Float, nullable=True)
    hit_distance_sc = Column(Float, nullable=True)
    hc_x = Column(Float, nullable=True)
    hc_y = Column(Float, nullable=True)
    spray_angle = Column(Float, nullable=True)

    # Expected stats
    estimated_ba_using_speedangle = Column(Float, nullable=True)
    estimated_woba_using_speedangle = Column(Float, nullable=True)
    babip_value = Column(Float, nullable=True)
    iso_value = Column(Float, nullable=True)
    barrel = Column(Boolean, default=False)

    # Context
    home_team = Column(String(10))
    away_team = Column(String(10))
    stand = Column(String(1))       # batter side for this PA
    p_throws = Column(String(1))    # pitcher throws

    season = Column(Integer, nullable=True)

    __table_args__ = (
        UniqueConstraint(
            "batter_id", "game_date", "at_bat_number", "pitch_number", "pitcher_id",
            name="uq_pitch_event"
        ),
        Index("ix_pitch_events_game_date", "game_date"),
        Index("ix_pitch_events_pitch_type", "pitch_type"),
        Index("ix_pitch_events_events", "events"),
        Index("ix_pitch_events_season", "season"),
    )


class BatterSeasonStats(Base):
    __tablename__ = "batter_season_stats"

    id = Column(Integer, primary_key=True, autoincrement=True)
    batter_id = Column(Integer, nullable=False, index=True)
    season = Column(Integer, nullable=False)

    # Traditional
    pa = Column(Integer, default=0)
    ab = Column(Integer, default=0)
    hits = Column(Integer, default=0)
    doubles = Column(Integer, default=0)
    triples = Column(Integer, default=0)
    home_runs = Column(Integer, default=0)
    rbi = Column(Integer, default=0)
    walks = Column(Integer, default=0)
    strikeouts = Column(Integer, default=0)
    hbp = Column(Integer, default=0)
    sac_fly = Column(Integer, default=0)
    stolen_bases = Column(Integer, default=0)

    ba = Column(Float, default=0.0)
    obp = Column(Float, default=0.0)
    slg = Column(Float, default=0.0)
    ops = Column(Float, default=0.0)

    # Statcast quality-of-contact
    avg_launch_speed = Column(Float, nullable=True)
    max_launch_speed = Column(Float, nullable=True)
    p90_launch_speed = Column(Float, nullable=True)
    hard_hit_rate = Column(Float, nullable=True)
    barrel_rate = Column(Float, nullable=True)
    avg_launch_angle = Column(Float, nullable=True)
    median_launch_angle = Column(Float, nullable=True)
    std_launch_angle = Column(Float, nullable=True)
    sweet_spot_rate = Column(Float, nullable=True)

    # Expected
    xba = Column(Float, nullable=True)
    xslg = Column(Float, nullable=True)
    xwoba = Column(Float, nullable=True)

    # Batted ball events count
    total_batted_balls = Column(Integer, default=0)
    total_barrels = Column(Integer, default=0)

    # Splits as JSON blobs for easy front-end consumption
    splits_vs_hand = Column(JSON, nullable=True)      # {"vs_L": {...}, "vs_R": {...}}
    splits_home_away = Column(JSON, nullable=True)     # {"home": {...}, "away": {...}}
    splits_by_count = Column(JSON, nullable=True)      # {"0-0": {...}, ...}
    splits_by_pitch_type = Column(JSON, nullable=True)  # {"FF": {...}, ...}

    __table_args__ = (
        UniqueConstraint("batter_id", "season", name="uq_batter_season"),
    )


class BatterProp(Base):
    __tablename__ = "batter_props"

    id = Column(Integer, primary_key=True, autoincrement=True)
    batter_id = Column(Integer, nullable=False, index=True)
    game_date = Column(Date, nullable=False)
    market = Column(String(50), nullable=False)  # Total Bases, Hits, Home Runs, Strikeouts
    line = Column(Float, nullable=False)
    odds_over = Column(Integer, nullable=True)     # American odds
    odds_under = Column(Integer, nullable=True)
    sportsbook = Column(String(50))
    source = Column(String(50), default="manual_stub")

    __table_args__ = (
        Index("ix_batter_props_date", "game_date"),
    )


class BatterPropProjection(Base):
    __tablename__ = "batter_prop_projections"

    id = Column(Integer, primary_key=True, autoincrement=True)
    batter_id = Column(Integer, nullable=False, index=True)
    game_date = Column(Date, nullable=False)
    season = Column(Integer, nullable=False)

    expected_hits = Column(Float, nullable=True)
    expected_total_bases = Column(Float, nullable=True)
    hr_prob = Column(Float, nullable=True)
    k_prob = Column(Float, nullable=True)
    walk_prob = Column(Float, nullable=True)
    expected_runs = Column(Float, nullable=True)

    model_version = Column(String(20), default="v1_simple")

    __table_args__ = (
        UniqueConstraint("batter_id", "game_date", "model_version", name="uq_projection"),
    )
