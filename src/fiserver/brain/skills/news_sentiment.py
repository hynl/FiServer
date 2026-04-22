"""News Sentiment Scan skill — real-time news fetch with sentiment aggregation."""

from __future__ import annotations

from collections import Counter

from fiserver.brain.skills.base import SkillResult
from fiserver.core.data.news import fetch_news


class NewsSentimentScanResult(SkillResult):
    """Result of the news_sentiment_scan skill."""

    currencies: list[str]
    article_count: int
    sentiment_breakdown: dict[str, int]
    dominant_sentiment: str
    top_headlines: list[str]

    def to_prompt_str(self) -> str:
        headlines_str = "\n  - ".join(self.top_headlines) if self.top_headlines else "none"
        breakdown = " | ".join(
            f"{k}: {v}" for k, v in self.sentiment_breakdown.items()
        )
        return (
            f"[News Sentiment Scan: {', '.join(self.currencies)}]\n"
            f"Articles scanned  : {self.article_count}\n"
            f"Sentiment split   : {breakdown}\n"
            f"Dominant sentiment: {self.dominant_sentiment}\n"
            f"Top Headlines     :\n  - {headlines_str}\n"
            f"Summary           : {self.summary}"
        )


async def run_news_sentiment_scan(
    currencies: list[str] | None = None,
    limit: int = 20,
) -> NewsSentimentScanResult:
    """Real-time news fetch with per-article sentiment aggregation.

    Unlike ``get_latest_news_context`` (which reads a pre-built Redis cache),
    this skill always calls the source APIs directly and aggregates the raw
    sentiment labels returned by the news provider.

    Use this when you need:
    - Freshness guarantee (not cached data)
    - Structured sentiment counts for quantitative reasoning
    - The actual headline list for qualitative review

    Args:
        currencies: Currency codes to filter by (default: ["ETH"]).
        limit: Max articles per source.

    Returns:
        NewsSentimentScanResult with breakdown and top headlines.
    """
    currencies = currencies or ["ETH"]
    articles = await fetch_news(currencies=currencies, limit=limit)

    raw_sentiments = [a.sentiment or "neutral" for a in articles]
    breakdown: dict[str, int] = dict(Counter(raw_sentiments))
    dominant = max(breakdown, key=lambda k: breakdown[k], default="neutral")

    top_headlines = [f"[{a.source}] {a.title}" for a in articles[:5]]

    summary = (
        f"Scanned {len(articles)} articles for {', '.join(currencies)}. "
        f"Dominant sentiment: {dominant}."
    )

    return NewsSentimentScanResult(
        skill_name="news_sentiment_scan",
        currencies=currencies,
        article_count=len(articles),
        sentiment_breakdown=breakdown,
        dominant_sentiment=dominant,
        top_headlines=top_headlines,
        summary=summary,
    )
