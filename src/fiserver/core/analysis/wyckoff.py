"""Wyckoff market cycle analysis."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

import pandas as pd


class WyckoffPhase(StrEnum):
    ACCUMULATION = "accumulation"
    MARKUP = "markup"
    DISTRIBUTION = "distribution"
    MARKDOWN = "markdown"
    UNKNOWN = "unknown"


class WyckoffEvent(StrEnum):
    PS = "preliminary_support"
    SC = "selling_climax"
    AR = "automatic_rally"
    ST = "secondary_test"
    SPRING = "spring"
    SOS = "sign_of_strength"
    LPS = "last_point_of_support"
    BC = "buying_climax"
    UTAD = "upthrust_after_distribution"


@dataclass
class WyckoffResult:
    phase: WyckoffPhase
    events: list[WyckoffEvent]
    confidence: float       # 0.0 - 1.0
    summary: str
    support_level: float | None = None
    resistance_level: float | None = None


async def analyze_wyckoff(ohlcv: pd.DataFrame) -> WyckoffResult:
    """Analyze OHLCV data and identify the current Wyckoff phase and events.

    Args:
        ohlcv: DataFrame with columns [open_time, open, high, low, close, volume]

    Returns:
        WyckoffResult with identified phase, events, and key price levels.

    TODO: implement detection logic.
    """
    raise NotImplementedError
