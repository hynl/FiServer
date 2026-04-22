"""News fetching entry point.

fetch_news() aggregates results across all registered sources (or a specific
subset). Callers don't need to know which sources are active.
"""

from __future__ import annotations

import asyncio

import structlog

import fiserver.core.data.sources  # noqa: F401 — ensures all sources are registered
from fiserver.core.data.sources.registry import get_all_sources, get_source
from fiserver.core.data.types import NewsItem

logger = structlog.get_logger(__name__)

__all__ = ["fetch_news", "NewsItem"]


async def fetch_news(
    currencies: list[str] | None = None,
    limit: int = 20,
    source_ids: list[str] | None = None,
) -> list[NewsItem]:
    """Fetch latest news, optionally scoped to specific currencies and/or sources.

    Args:
        currencies: Currency codes to filter by. Defaults to ["ETH"].
        limit: Max articles per source.
        source_ids: Which sources to query. Defaults to all registered sources.

    Returns:
        Deduplicated list of NewsItem, sorted by published_at descending.
    """
    if currencies is None:
        currencies = ["ETH"]

    sources = (
        [get_source(sid) for sid in source_ids]
        if source_ids
        else get_all_sources()
    )

    tasks = [src.fetch(currencies=currencies, limit=limit) for src in sources]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    articles: list[NewsItem] = []
    for source, result in zip(sources, results):
        if isinstance(result, Exception):
            logger.error(
                "news_source_fetch_failed",
                source_id=source.source_id,
                error=str(result),
            )
        else:
            articles.extend(result)

    seen_ids: set[str] = set()
    unique: list[NewsItem] = []
    for item in articles:
        dedup_key = f"{item.source_id}:{item.external_id or item.url}"
        if dedup_key not in seen_ids:
            seen_ids.add(dedup_key)
            unique.append(item)

    unique.sort(key=lambda x: x.published_at, reverse=True)
    return unique
