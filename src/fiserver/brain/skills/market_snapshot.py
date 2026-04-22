"""Market Snapshot skill — price + cached news context in one fast call."""

from __future__ import annotations

import redis

from fiserver.brain.skills.base import SkillResult
from fiserver.config import settings
from fiserver.core.data.market import fetch_price
from fiserver.workers.constants import REDIS_KEY_ETH_NEWS_SUMMARY

_NO_CACHE_MSG = (
    "No cached news summary available yet. "
    "The background worker may not have completed its first cycle."
)


class MarketSnapshotResult(SkillResult):
    """Result of the market_snapshot skill."""

    symbol: str
    price: float
    news_summary: str

    def to_prompt_str(self) -> str:
        return (
            f"[Market Snapshot: {self.symbol}]\n"
            f"Current Price : {self.price}\n"
            f"News Context  :\n{self.news_summary}\n"
            f"Summary       : {self.summary}"
        )


async def run_market_snapshot(symbol: str = "ETHUSDT") -> MarketSnapshotResult:
    """Quick market orientation: current spot price + latest ETH news context.

    Designed to be called *first* in any analysis chain because it is fast:
    the news part reads from Redis (no external API call) and the price
    fetch is a single lightweight ticker request.

    Args:
        symbol: Trading pair symbol (default: ETHUSDT).

    Returns:
        MarketSnapshotResult with price and news_summary populated.
    """
    price = await fetch_price(symbol)

    r = redis.Redis.from_url(settings.redis_url, decode_responses=True)
    news_summary: str = r.get(REDIS_KEY_ETH_NEWS_SUMMARY) or _NO_CACHE_MSG

    summary = (
        f"{symbol} is currently trading at {price}. "
        f"See news_summary for the latest market context."
    )

    return MarketSnapshotResult(
        skill_name="market_snapshot",
        symbol=symbol,
        price=price,
        news_summary=news_summary,
        summary=summary,
    )
