"""Chart pattern detection: support/resistance, trend lines, classic patterns."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

import pandas as pd


class PatternType(StrEnum):
    HEAD_AND_SHOULDERS = "head_and_shoulders"
    INVERSE_HEAD_AND_SHOULDERS = "inverse_head_and_shoulders"
    DOUBLE_TOP = "double_top"
    DOUBLE_BOTTOM = "double_bottom"
    ASCENDING_TRIANGLE = "ascending_triangle"
    DESCENDING_TRIANGLE = "descending_triangle"
    SYMMETRICAL_TRIANGLE = "symmetrical_triangle"
    BULL_FLAG = "bull_flag"
    BEAR_FLAG = "bear_flag"
    RISING_WEDGE = "rising_wedge"
    FALLING_WEDGE = "falling_wedge"


class PatternBias(StrEnum):
    BULLISH = "bullish"
    BEARISH = "bearish"
    NEUTRAL = "neutral"


@dataclass
class DetectedPattern:
    pattern_type: PatternType
    bias: PatternBias
    confidence: float           # 0.0 - 1.0
    start_index: int
    end_index: int
    target_price: float | None  # projected price target
    stop_price: float | None    # invalidation level
    summary: str


async def detect_chart_patterns(ohlcv: pd.DataFrame) -> list[DetectedPattern]:
    """Scan OHLCV data for classic chart patterns.

    Args:
        ohlcv: DataFrame with columns [open_time, open, high, low, close, volume]

    Returns:
        List of detected patterns sorted by confidence descending.

    TODO: implement pattern detection logic.
    """
    raise NotImplementedError
