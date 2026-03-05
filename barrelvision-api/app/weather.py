"""
NWS (National Weather Service) API client for BarrelVision.

Fetches weather forecasts for outdoor MLB ballparks using the free
api.weather.gov endpoints.  No API key required — only a descriptive
User-Agent header per NWS guidelines.

Includes a simple in-memory cache keyed by (lat, lon, hour) so we
don't re-fetch on every page load.
"""

import time
import logging
from datetime import datetime, timezone
from typing import Optional, Dict, Any, Tuple

import requests

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": "BarrelVision/1.0 (barrelvision-app@example.com)",
    "Accept": "application/geo+json",
}

# ── Simple in-memory cache ────────────────────────────────────────────
# Key: (lat_rounded, lon_rounded, hour_bucket)
# Value: (timestamp, forecast_periods_list)
_CACHE: Dict[Tuple, Tuple[float, list]] = {}
_CACHE_TTL = 3600  # 1 hour


def _cache_key(lat: float, lon: float) -> Tuple:
    """Round coords to 2 decimals + current hour bucket."""
    now_hour = datetime.now(timezone.utc).strftime("%Y%m%d%H")
    return (round(lat, 2), round(lon, 2), now_hour)


def _get_cached(key: Tuple) -> Optional[list]:
    entry = _CACHE.get(key)
    if entry and (time.time() - entry[0]) < _CACHE_TTL:
        return entry[1]
    return None


def _set_cache(key: Tuple, periods: list):
    _CACHE[key] = (time.time(), periods)
    # Evict old entries if cache gets large
    if len(_CACHE) > 200:
        cutoff = time.time() - _CACHE_TTL
        stale = [k for k, v in _CACHE.items() if v[0] < cutoff]
        for k in stale:
            del _CACHE[k]


# ── NWS API calls ─────────────────────────────────────────────────────

def get_gridpoint_forecast(lat: float, lon: float) -> Optional[list]:
    """
    Fetch the NWS hourly forecast for a (lat, lon) coordinate.

    1. GET /points/{lat},{lon} → discover the forecast grid
    2. GET the forecastHourly URL → list of hourly periods

    Returns a list of period dicts, or None on failure.
    """
    key = _cache_key(lat, lon)
    cached = _get_cached(key)
    if cached is not None:
        return cached

    try:
        # Step 1: resolve grid
        points_url = f"https://api.weather.gov/points/{lat:.4f},{lon:.4f}"
        resp = requests.get(points_url, headers=HEADERS, timeout=8)
        resp.raise_for_status()
        data = resp.json()

        forecast_url = data.get("properties", {}).get("forecastHourly")
        if not forecast_url:
            # Fall back to the regular (non-hourly) forecast
            forecast_url = data.get("properties", {}).get("forecast")
        if not forecast_url:
            logger.warning("NWS /points response has no forecast URL for (%s, %s)", lat, lon)
            return None

        # Step 2: get forecast periods
        resp2 = requests.get(forecast_url, headers=HEADERS, timeout=8)
        resp2.raise_for_status()
        periods = resp2.json().get("properties", {}).get("periods", [])

        _set_cache(key, periods)
        return periods

    except requests.RequestException as exc:
        logger.error("NWS API error for (%s, %s): %s", lat, lon, exc)
        return None
    except (KeyError, ValueError) as exc:
        logger.error("NWS parse error for (%s, %s): %s", lat, lon, exc)
        return None


def pick_period_for_time(
    periods: list,
    target_utc: datetime,
) -> Optional[Dict[str, Any]]:
    """
    Find the forecast period that brackets *target_utc*.
    Falls back to the nearest period if no exact bracket is found.
    """
    if not periods:
        return None

    best = None
    best_delta = None

    for p in periods:
        start_str = p.get("startTime", "")
        end_str = p.get("endTime", "")
        try:
            start = datetime.fromisoformat(start_str)
            end = datetime.fromisoformat(end_str)
        except (ValueError, TypeError):
            continue

        # Exact bracket
        if start <= target_utc < end:
            return p

        delta = abs((start - target_utc).total_seconds())
        if best_delta is None or delta < best_delta:
            best_delta = delta
            best = p

    return best


def forecast_for_ballpark(
    lat: float,
    lon: float,
    game_datetime_utc: datetime,
) -> Optional[Dict[str, Any]]:
    """
    High-level helper: fetch the NWS forecast, pick the right period,
    and return a simplified weather dict ready for the API response.
    """
    periods = get_gridpoint_forecast(lat, lon)
    if not periods:
        return None

    period = pick_period_for_time(periods, game_datetime_utc)
    if not period:
        return None

    # Extract precip probability — NWS nests it differently
    precip = period.get("probabilityOfPrecipitation", {})
    if isinstance(precip, dict):
        precip_value = precip.get("value")  # could be None or int
    else:
        precip_value = precip

    return {
        "source": "nws",
        "startTime": period.get("startTime"),
        "temperature": period.get("temperature"),
        "temperatureUnit": period.get("temperatureUnit", "F"),
        "windSpeed": period.get("windSpeed", ""),
        "windDirection": period.get("windDirection", ""),
        "shortForecast": period.get("shortForecast", ""),
        "icon": period.get("icon", ""),
        "probabilityOfPrecipitation": precip_value,
        "isDaytime": period.get("isDaytime", True),
    }
