"""FastMCP server — exposes core tools and brain skills to AI assistants / IDEs.

Unlike the FastAPI layer (which triggers full LangGraph runs), the MCP server
exposes individual tool functions AND composite skill functions so the calling
AI (e.g. Cursor) can orchestrate them itself at whatever granularity it needs.

Tool tiers
----------
Skill tools   (preferred)  — composite, combine multiple data sources in one
                              call; return structured Pydantic objects.
Atomic tools               — single-purpose; use when fine-grained access is
                              needed or when a skill is too broad.
"""

from __future__ import annotations

import redis
import structlog
from fastmcp import FastMCP

from fiserver.brain.skills import (
    MarketSnapshotResult,
    NewsEventAnalysisResult,
    NewsSentimentScanResult,
    TechnicalDeepDiveResult,
    run_market_snapshot,
    run_news_event_analysis,
    run_news_sentiment_scan,
    run_technical_deep_dive,
)
from fiserver.config import settings
from fiserver.core.analysis.patterns import DetectedPattern, detect_chart_patterns
from fiserver.core.analysis.volume import VolumeAnalysisResult, analyze_volume
from fiserver.core.analysis.wyckoff import WyckoffResult, analyze_wyckoff
from fiserver.core.data.market import fetch_ohlcv, fetch_price
from fiserver.core.data.news import fetch_news
from fiserver.core.data.types import NewsItem
from fiserver.workers.constants import REDIS_KEY_ETH_NEWS_SUMMARY

logger = structlog.get_logger(__name__)

mcp = FastMCP(
    name="FiServer",
    instructions=(
        "Financial analysis tools for Ethereum (ETH).\n\n"
        "SKILL TOOLS (composite, prefer these):\n"
        "- get_market_snapshot      : price + cached news in one fast call\n"
        "- get_technical_deep_dive  : Wyckoff + volume + patterns in parallel\n"
        "- get_news_event_analysis  : LLM scores each article 0-10, selects top-N,"
        " synthesises event landscape  ← use for deep news-driven analysis\n"
        "- get_news_sentiment_scan  : real-time news with sentiment aggregation\n\n"
        "ATOMIC TOOLS (single-purpose, for granular access):\n"
        "- get_latest_news_context  : fast cached ETH news summary\n"
        "- get_latest_news_raw      : real-time structured news articles\n"
        "- get_eth_price            : current spot price\n"
        "- get_wyckoff_analysis     : Wyckoff market cycle phase\n"
        "- get_volume_analysis      : OBV / VWAP / CVD analysis\n"
        "- get_chart_patterns       : classic chart pattern detection"
    ),
)


# ---------------------------------------------------------------------------
# Skill tools
# ---------------------------------------------------------------------------

@mcp.tool()
async def get_market_snapshot(symbol: str = "ETHUSDT") -> MarketSnapshotResult:
    """Quick market orientation: current spot price + latest ETH news context.

    Reads news from the Redis cache (no external API call) so this is the
    fastest tool available.  Call this first to anchor the analysis.
    """
    return await run_market_snapshot(symbol=symbol)


@mcp.tool()
async def get_technical_deep_dive(
    symbol: str = "ETHUSDT",
    interval: str = "4h",
) -> TechnicalDeepDiveResult:
    """Comprehensive technical analysis: Wyckoff + volume + chart patterns.

    All three analyses run concurrently.  Equivalent to calling
    get_wyckoff_analysis + get_volume_analysis + get_chart_patterns but
    faster and returns a unified result object.
    """
    return await run_technical_deep_dive(symbol=symbol, interval=interval)


@mcp.tool()
async def get_news_event_analysis(
    currencies: list[str] | None = None,
    fetch_limit: int = 30,
    top_n: int = 10,
) -> NewsEventAnalysisResult:
    """Deep news event analysis powered by LLM.

    Pipeline: fetch articles → score each 0–10 (single batch LLM call) →
    select top-N by impact → synthesise event landscape (second LLM call).

    Scoring scale: 0 = extremely bearish, 5 = neutral, 10 = extremely bullish.
    Top-N articles are ranked by |score − 5| so the most directionally
    significant articles surface first regardless of bias direction.

    Args:
        currencies:   Currency codes to analyse (default: ["ETH"]).
        fetch_limit:  Total articles to fetch before scoring (default: 30).
        top_n:        Articles to include in the final result (default: 10).
    """
    return await run_news_event_analysis(
        currencies=currencies,
        fetch_limit=fetch_limit,
        top_n=top_n,
    )


@mcp.tool()
async def get_news_sentiment_scan(
    currencies: list[str] | None = None,
    limit: int = 20,
) -> NewsSentimentScanResult:
    """Real-time news fetch with per-article sentiment aggregation.

    Always calls source APIs directly (bypasses cache).  Use when you need
    a freshness guarantee or structured sentiment counts.
    """
    return await run_news_sentiment_scan(currencies=currencies, limit=limit)


# ---------------------------------------------------------------------------
# Atomic tools
# ---------------------------------------------------------------------------

@mcp.tool()
async def get_eth_price(symbol: str = "ETHUSDT") -> float:
    """Get the current spot price of a crypto asset."""
    return await fetch_price(symbol)


@mcp.tool()
def get_latest_news_context() -> str:
    """Return the pre-built ETH news summary from the background worker.

    The Celery Beat task refreshes this every 5 minutes by fetching from
    CryptoPanic and asking an LLM to summarise the headlines.
    If no summary is cached yet (worker hasn't run), returns a notice.
    """
    r = redis.Redis.from_url(settings.redis_url, decode_responses=True)
    summary = r.get(REDIS_KEY_ETH_NEWS_SUMMARY)
    if summary is None:
        return (
            "No ETH news summary available yet. "
            "The background worker may not have run its first cycle. "
            "Please try again in a few minutes."
        )
    return summary


@mcp.tool()
async def get_latest_news_raw(
    currencies: list[str] | None = None,
    limit: int = 10,
) -> list[NewsItem]:
    """Fetch ETH news in real-time (bypasses cache, calls source APIs directly).

    Prefer get_latest_news_context() for low-latency cached access.
    Use this when you need fresh structured article data.
    """
    return await fetch_news(currencies=currencies or ["ETH"], limit=limit)


@mcp.tool()
async def get_wyckoff_analysis(
    symbol: str = "ETHUSDT",
    interval: str = "4h",
    limit: int = 200,
) -> WyckoffResult:
    """Analyze the Wyckoff market cycle phase for a symbol."""
    ohlcv = await fetch_ohlcv(symbol=symbol, interval=interval, limit=limit)  # type: ignore[arg-type]
    return await analyze_wyckoff(ohlcv)


@mcp.tool()
async def get_volume_analysis(
    symbol: str = "ETHUSDT",
    interval: str = "1h",
    limit: int = 100,
) -> VolumeAnalysisResult:
    """Analyze volume anomalies, OBV, VWAP, and CVD for a symbol."""
    ohlcv = await fetch_ohlcv(symbol=symbol, interval=interval, limit=limit)  # type: ignore[arg-type]
    return await analyze_volume(ohlcv)


@mcp.tool()
async def get_chart_patterns(
    symbol: str = "ETHUSDT",
    interval: str = "4h",
    limit: int = 300,
) -> list[DetectedPattern]:
    """Detect classic chart patterns (H&S, triangles, flags, wedges, etc.)."""
    ohlcv = await fetch_ohlcv(symbol=symbol, interval=interval, limit=limit)  # type: ignore[arg-type]
    return await detect_chart_patterns(ohlcv)


def main() -> None:
    logger.info("fiserver_mcp_started", host=settings.mcp_host, port=settings.mcp_port)
    mcp.run(transport="streamable-http", host=settings.mcp_host, port=settings.mcp_port)


if __name__ == "__main__":
    main()
