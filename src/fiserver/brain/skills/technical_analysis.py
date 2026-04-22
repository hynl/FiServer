"""Technical Deep Dive skill — Wyckoff + Volume + Patterns in one parallel call."""

from __future__ import annotations

import asyncio

from fiserver.brain.skills.base import SkillResult
from fiserver.core.analysis.patterns import detect_chart_patterns
from fiserver.core.analysis.volume import analyze_volume
from fiserver.core.analysis.wyckoff import analyze_wyckoff
from fiserver.core.data.market import fetch_ohlcv


class TechnicalDeepDiveResult(SkillResult):
    """Result of the technical_deep_dive skill."""

    symbol: str
    interval: str
    wyckoff_phase: str
    wyckoff_confidence: float
    wyckoff_events: list[str]
    volume_signal: str
    vwap: float
    volume_ratio: float
    top_patterns: list[str]
    support_level: float | None
    resistance_level: float | None

    def to_prompt_str(self) -> str:
        patterns_str = (
            "\n  - ".join(self.top_patterns) if self.top_patterns else "none detected"
        )
        return (
            f"[Technical Deep Dive: {self.symbol} {self.interval}]\n"
            f"Wyckoff Phase  : {self.wyckoff_phase}"
            f" (confidence: {self.wyckoff_confidence:.0%})\n"
            f"Wyckoff Events : {', '.join(self.wyckoff_events) or 'none'}\n"
            f"Volume Signal  : {self.volume_signal}"
            f" | VWAP: {self.vwap:.4f}"
            f" | Vol Ratio: {self.volume_ratio:.2f}x\n"
            f"Chart Patterns :\n  - {patterns_str}\n"
            f"Support        : {self.support_level}\n"
            f"Resistance     : {self.resistance_level}\n"
            f"Summary        : {self.summary}"
        )


async def run_technical_deep_dive(
    symbol: str = "ETHUSDT",
    interval: str = "4h",
) -> TechnicalDeepDiveResult:
    """Comprehensive technical analysis combining Wyckoff, volume, and chart patterns.

    Two OHLCV fetches are issued concurrently (4h for structure analysis,
    1h for volume detail), then the three analysis functions also run in
    parallel via ``asyncio.gather``, minimising total latency.

    Args:
        symbol: Trading pair symbol (default: ETHUSDT).
        interval: Primary candlestick interval for Wyckoff and pattern
            detection (default: 4h).  Volume analysis always uses 1h bars.

    Returns:
        TechnicalDeepDiveResult with all technical signals unified.
    """
    ohlcv_primary, ohlcv_1h = await asyncio.gather(
        fetch_ohlcv(symbol=symbol, interval=interval, limit=300),
        fetch_ohlcv(symbol=symbol, interval="1h", limit=100),
    )

    wyckoff, volume, patterns = await asyncio.gather(
        analyze_wyckoff(ohlcv_primary),   # type: ignore[arg-type]
        analyze_volume(ohlcv_1h),         # type: ignore[arg-type]
        detect_chart_patterns(ohlcv_primary),  # type: ignore[arg-type]
    )

    top_patterns = [
        f"{p.pattern_type} ({p.bias}, conf={p.confidence:.0%}): {p.summary}"
        for p in sorted(patterns, key=lambda x: x.confidence, reverse=True)[:3]
    ]

    top_pattern_label = patterns[0].pattern_type if patterns else "no pattern"
    summary = (
        f"Wyckoff: {wyckoff.phase} | "
        f"Volume: {volume.signal} | "
        f"Top pattern: {top_pattern_label}"
    )

    return TechnicalDeepDiveResult(
        skill_name="technical_deep_dive",
        symbol=symbol,
        interval=interval,
        wyckoff_phase=str(wyckoff.phase),
        wyckoff_confidence=wyckoff.confidence,
        wyckoff_events=[str(e) for e in wyckoff.events],
        volume_signal=str(volume.signal),
        vwap=volume.vwap,
        volume_ratio=volume.volume_ratio,
        top_patterns=top_patterns,
        support_level=wyckoff.support_level,
        resistance_level=wyckoff.resistance_level,
        summary=summary,
    )
