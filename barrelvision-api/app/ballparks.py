"""
MLB ballpark metadata — stadium locations, roof types, and coordinates.

Used for weather integration: outdoor parks query the NWS API,
domes / retractable roofs get a simple badge instead.
"""

from typing import Optional, Dict, Any


# ── Full MLB ballpark registry ────────────────────────────────────────
# Key: team abbreviation (matches Batter.team in the DB)
BALLPARKS: Dict[str, Dict[str, Any]] = {
    # ── NL East ──
    "ATL": {
        "team": "ATL", "name": "Truist Park",
        "lat": 33.8908, "lon": -84.4678, "roof_type": "outdoor",
    },
    "MIA": {
        "team": "MIA", "name": "loanDepot park",
        "lat": 25.7781, "lon": -80.2196, "roof_type": "retractable",
    },
    "NYM": {
        "team": "NYM", "name": "Citi Field",
        "lat": 40.7571, "lon": -73.8458, "roof_type": "outdoor",
    },
    "PHI": {
        "team": "PHI", "name": "Citizens Bank Park",
        "lat": 39.9061, "lon": -75.1665, "roof_type": "outdoor",
    },
    "WSH": {
        "team": "WSH", "name": "Nationals Park",
        "lat": 38.8730, "lon": -77.0074, "roof_type": "outdoor",
    },
    # ── NL Central ──
    "CHC": {
        "team": "CHC", "name": "Wrigley Field",
        "lat": 41.9484, "lon": -87.6553, "roof_type": "outdoor",
    },
    "CIN": {
        "team": "CIN", "name": "Great American Ball Park",
        "lat": 39.0974, "lon": -84.5065, "roof_type": "outdoor",
    },
    "MIL": {
        "team": "MIL", "name": "American Family Field",
        "lat": 43.0280, "lon": -87.9712, "roof_type": "retractable",
    },
    "PIT": {
        "team": "PIT", "name": "PNC Park",
        "lat": 40.4469, "lon": -80.0057, "roof_type": "outdoor",
    },
    "STL": {
        "team": "STL", "name": "Busch Stadium",
        "lat": 38.6226, "lon": -90.1928, "roof_type": "outdoor",
    },
    # ── NL West ──
    "ARI": {
        "team": "ARI", "name": "Chase Field",
        "lat": 33.4453, "lon": -112.0667, "roof_type": "retractable",
    },
    "COL": {
        "team": "COL", "name": "Coors Field",
        "lat": 39.7559, "lon": -104.9942, "roof_type": "outdoor",
    },
    "LAD": {
        "team": "LAD", "name": "Dodger Stadium",
        "lat": 34.0739, "lon": -118.2400, "roof_type": "outdoor",
    },
    "SD": {
        "team": "SD", "name": "Petco Park",
        "lat": 32.7076, "lon": -117.1570, "roof_type": "outdoor",
    },
    "SF": {
        "team": "SF", "name": "Oracle Park",
        "lat": 37.7786, "lon": -122.3893, "roof_type": "outdoor",
    },
    # ── AL East ──
    "BAL": {
        "team": "BAL", "name": "Oriole Park at Camden Yards",
        "lat": 39.2838, "lon": -76.6216, "roof_type": "outdoor",
    },
    "BOS": {
        "team": "BOS", "name": "Fenway Park",
        "lat": 42.3467, "lon": -71.0972, "roof_type": "outdoor",
    },
    "NYY": {
        "team": "NYY", "name": "Yankee Stadium",
        "lat": 40.8296, "lon": -73.9262, "roof_type": "outdoor",
    },
    "TB": {
        "team": "TB", "name": "Tropicana Field",
        "lat": 27.7682, "lon": -82.6534, "roof_type": "dome",
    },
    "TOR": {
        "team": "TOR", "name": "Rogers Centre",
        "lat": 43.6414, "lon": -79.3894, "roof_type": "retractable",
    },
    # ── AL Central ──
    "CWS": {
        "team": "CWS", "name": "Guaranteed Rate Field",
        "lat": 41.8299, "lon": -87.6338, "roof_type": "outdoor",
    },
    "CLE": {
        "team": "CLE", "name": "Progressive Field",
        "lat": 41.4962, "lon": -81.6852, "roof_type": "outdoor",
    },
    "DET": {
        "team": "DET", "name": "Comerica Park",
        "lat": 42.3390, "lon": -83.0485, "roof_type": "outdoor",
    },
    "KC": {
        "team": "KC", "name": "Kauffman Stadium",
        "lat": 39.0517, "lon": -94.4803, "roof_type": "outdoor",
    },
    "MIN": {
        "team": "MIN", "name": "Target Field",
        "lat": 44.9818, "lon": -93.2775, "roof_type": "outdoor",
    },
    # ── AL West ──
    "HOU": {
        "team": "HOU", "name": "Minute Maid Park",
        "lat": 29.7573, "lon": -95.3555, "roof_type": "retractable",
    },
    "LAA": {
        "team": "LAA", "name": "Angel Stadium",
        "lat": 33.8003, "lon": -117.8827, "roof_type": "outdoor",
    },
    "OAK": {
        "team": "OAK", "name": "Oakland Coliseum",
        "lat": 37.7516, "lon": -122.2005, "roof_type": "outdoor",
    },
    "SEA": {
        "team": "SEA", "name": "T-Mobile Park",
        "lat": 47.5914, "lon": -122.3325, "roof_type": "retractable",
    },
    "TEX": {
        "team": "TEX", "name": "Globe Life Field",
        "lat": 32.7473, "lon": -97.0842, "roof_type": "retractable",
    },
}


def get_ballpark_for_team(team_abbr: str) -> Optional[Dict[str, Any]]:
    """Look up ballpark metadata by team abbreviation (case-insensitive)."""
    return BALLPARKS.get(team_abbr.upper())


def is_indoor(team_abbr: str) -> bool:
    """True if the team's home park is a dome or retractable roof."""
    park = get_ballpark_for_team(team_abbr)
    if not park:
        return False
    return park["roof_type"] in ("dome", "retractable")
