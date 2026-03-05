"""Base interface for odds/prop providers."""

from abc import ABC, abstractmethod
from datetime import date
from typing import List, Dict, Any


class PropsProvider(ABC):
    """Abstract base class for player prop line providers."""

    @abstractmethod
    def get_props(self, game_date: date, batter_ids: List[int] | None = None) -> List[Dict[str, Any]]:
        """
        Return prop lines for the given date.

        Each dict should contain:
            batter_id: int
            game_date: date
            market: str  (e.g. "Hits", "Total Bases", "Home Runs", "Strikeouts")
            line: float
            odds_over: int  (American odds)
            odds_under: int
            sportsbook: str
            source: str
        """
        ...

    @abstractmethod
    def name(self) -> str:
        ...
