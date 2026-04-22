"""LangChain tool wrappers around core capability functions and brain skills.

Two tiers of tools are exported:

Atomic tools  — thin adapters over a single ``core/`` function; useful when
               the agent needs one specific data point.

Skill tools   — composite wrappers over ``brain/skills/``; each skill
               combines several core calls (often in parallel) and returns
               a rich, LLM-ready string.  Prefer these for typical analysis
               queries to reduce round-trips and token usage.
"""

from __future__ import annotations

from langchain_core.tools import tool

from fiserver.brain.skills import (
    run_market_snapshot,
    run_news_event_analysis,
    run_news_sentiment_scan,
    run_technical_deep_dive,
)
from fiserver.core.analysis.patterns import detect_chart_patterns
from fiserver.core.analysis.volume import analyze_volume
from fiserver.core.analysis.wyckoff import analyze_wyckoff
from fiserver.core.data.market import fetch_ohlcv, fetch_price
from fiserver.core.data.news import fetch_news


# ---------------------------------------------------------------------------
# Atomic tools
# ---------------------------------------------------------------------------

@tool
async def tool_fetch_price(symbol: str = "ETHUSDT") -> str:
    """Get the current spot price of a crypto asset (default: ETHUSDT)."""
    price = await fetch_price(symbol)
    return f"Current price of {symbol}: {price}"


@tool
async def tool_fetch_news(currencies: list[str] | None = None, limit: int = 10) -> str:
    """Fetch the latest crypto news articles for one or more currency codes.

    Args:
        currencies: List of currency codes to filter by, e.g. ["ETH", "BTC"].
                    Defaults to ["ETH"] when omitted.
        limit: Maximum number of articles per source.
    """
    items = await fetch_news(currencies=currencies, limit=limit)
    lines = [f"- [{i.source}] {i.title} (sentiment: {i.sentiment})" for i in items]
    return "\n".join(lines) or "No news found."


@tool
async def tool_analyze_wyckoff(
    symbol: str = "ETHUSDT",
    interval: str = "4h",
    limit: int = 200,
) -> str:
    """Analyze Wyckoff market cycle phase for a given symbol and timeframe."""
    ohlcv = await fetch_ohlcv(symbol=symbol, interval=interval, limit=limit)  # type: ignore[arg-type]
    result = await analyze_wyckoff(ohlcv)
    return (
        f"Wyckoff Phase: {result.phase}\n"
        f"Events: {', '.join(result.events)}\n"
        f"Confidence: {result.confidence:.0%}\n"
        f"Support: {result.support_level}  Resistance: {result.resistance_level}\n"
        f"Summary: {result.summary}"
    )


@tool
async def tool_analyze_volume(
    symbol: str = "ETHUSDT",
    interval: str = "1h",
    limit: int = 100,
) -> str:
    """Analyze volume anomalies, OBV, VWAP, and CVD for a symbol."""
    ohlcv = await fetch_ohlcv(symbol=symbol, interval=interval, limit=limit)  # type: ignore[arg-type]
    result = await analyze_volume(ohlcv)
    return (
        f"Volume Signal: {result.signal}\n"
        f"VWAP: {result.vwap:.4f}\n"
        f"Volume Ratio (current/avg): {result.volume_ratio:.2f}x\n"
        f"Summary: {result.summary}"
    )


@tool
async def tool_detect_patterns(
    symbol: str = "ETHUSDT",
    interval: str = "4h",
    limit: int = 300,
) -> str:
    """Detect classic chart patterns (H&S, triangles, flags, wedges, etc.)."""
    ohlcv = await fetch_ohlcv(symbol=symbol, interval=interval, limit=limit)  # type: ignore[arg-type]
    patterns = await detect_chart_patterns(ohlcv)
    if not patterns:
        return "No significant patterns detected."
    lines = [
        f"- {p.pattern_type} ({p.bias}, confidence={p.confidence:.0%}): {p.summary}"
        for p in patterns
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Skill tools (composite — prefer these for typical analysis queries)
# ---------------------------------------------------------------------------

@tool
async def skill_market_snapshot(symbol: str = "ETHUSDT") -> str:
    """Quick market orientation: current price + latest cached ETH news context.

    This is the fastest tool available — the news part reads from Redis
    (no external API call).  Call this first to anchor the analysis before
    using deeper tools.
    """
    result = await run_market_snapshot(symbol=symbol)
    return result.to_prompt_str()


@tool
async def skill_technical_deep_dive(
    symbol: str = "ETHUSDT",
    interval: str = "4h",
) -> str:
    """Comprehensive technical analysis in a single call.

    Runs Wyckoff cycle detection, volume analysis (OBV / VWAP / CVD), and
    chart pattern detection concurrently and returns a unified summary.
    Equivalent to calling tool_analyze_wyckoff + tool_analyze_volume +
    tool_detect_patterns, but faster due to parallelism.
    """
    result = await run_technical_deep_dive(symbol=symbol, interval=interval)
    return result.to_prompt_str()


@tool
async def skill_news_sentiment_scan(
    currencies: list[str] | None = None,
    limit: int = 20,
) -> str:
    """Real-time news scan with per-article sentiment aggregation.

    Unlike skill_market_snapshot (which uses a cached summary), this tool
    always fetches fresh articles and returns structured sentiment counts
    alongside the top headlines.  Use when you need a freshness guarantee
    or quantitative sentiment data.
    """
    result = await run_news_sentiment_scan(currencies=currencies, limit=limit)
    return result.to_prompt_str()


@tool
async def skill_news_event_analysis(
    currencies: list[str] | None = None,
    fetch_limit: int = 30,
    top_n: int = 10,
) -> str:
    """Deep news event analysis: fetch articles, score each 0–10 for sentiment
    impact, select the most impactful top-N, then synthesise the event landscape.

    Scoring scale: 0 = extremely bearish, 5 = neutral, 10 = extremely bullish.
    Top-N selection ranks by absolute distance from neutral (most impactful first),
    so extreme scores on either side surface before mildly-directional articles.

    Use this when you need a comprehensive, LLM-reasoned news view rather than
    a raw article list or simple sentiment counts.
    """
    result = await run_news_event_analysis(
        currencies=currencies,
        fetch_limit=fetch_limit,
        top_n=top_n,
    )
    return result.to_prompt_str()


# ---------------------------------------------------------------------------
# Tool registry
# ---------------------------------------------------------------------------

# Skill tools are listed first; the LLM will prefer them for typical queries.
# Atomic tools remain available for cases that need surgical data access.
ALL_TOOLS = [
    # -- skill tier --
    skill_market_snapshot,
    skill_technical_deep_dive,
    skill_news_event_analysis,
    skill_news_sentiment_scan,
    # -- atomic tier --
    tool_fetch_price,
    tool_fetch_news,
    tool_analyze_wyckoff,
    tool_analyze_volume,
    tool_detect_patterns,
]
