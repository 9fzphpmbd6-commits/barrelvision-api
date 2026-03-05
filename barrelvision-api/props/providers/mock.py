"""Mock provider that returns sample prop lines for demonstration."""

from datetime import date
from typing import List, Dict, Any

from props.providers.base import PropsProvider


# Sample prop lines for well-known player IDs
_SAMPLE_PROPS = {
    # Aaron Judge
    592450: {"Hits": 1.5, "Total Bases": 2.5, "Home Runs": 0.5, "Strikeouts": 1.5},
    # Shohei Ohtani
    660271: {"Hits": 1.5, "Total Bases": 2.5, "Home Runs": 0.5, "Strikeouts": 1.5},
    # Mookie Betts
    605141: {"Hits": 1.5, "Total Bases": 1.5, "Home Runs": 0.5, "Strikeouts": 0.5},
    # Juan Soto
    665742: {"Hits": 1.5, "Total Bases": 2.5, "Home Runs": 0.5, "Strikeouts": 1.5},
    # Freddie Freeman
    518692: {"Hits": 1.5, "Total Bases": 1.5, "Home Runs": 0.5, "Strikeouts": 0.5},
    # Ronald Acuna Jr.
    660670: {"Hits": 1.5, "Total Bases": 2.5, "Home Runs": 0.5, "Strikeouts": 1.5},
    # Mike Trout
    545361: {"Hits": 0.5, "Total Bases": 1.5, "Home Runs": 0.5, "Strikeouts": 1.5},
    # Corey Seager
    608369: {"Hits": 1.5, "Total Bases": 2.5, "Home Runs": 0.5, "Strikeouts": 1.5},
    # Yordan Alvarez
    670541: {"Hits": 1.5, "Total Bases": 2.5, "Home Runs": 0.5, "Strikeouts": 1.5},
    # Matt Olson
    621566: {"Hits": 1.5, "Total Bases": 1.5, "Home Runs": 0.5, "Strikeouts": 1.5},
}


class MockProvider(PropsProvider):
    """Returns hardcoded sample prop lines for demo purposes."""

    def name(self) -> str:
        return "mock"

    def get_props(self, game_date: date, batter_ids: List[int] | None = None) -> List[Dict[str, Any]]:
        results = []
        source_batters = _SAMPLE_PROPS if batter_ids is None else {
            bid: _SAMPLE_PROPS[bid] for bid in batter_ids if bid in _SAMPLE_PROPS
        }
        for batter_id, markets in source_batters.items():
            for market, line in markets.items():
                results.append({
                    "batter_id": batter_id,
                    "game_date": game_date,
                    "market": market,
                    "line": line,
                    "odds_over": -110,
                    "odds_under": -110,
                    "sportsbook": "MockBook",
                    "source": "manual_stub",
                })
        return results
