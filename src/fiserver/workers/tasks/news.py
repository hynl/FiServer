"""News fetching & summarization Celery task.

Full pipeline (runs every N minutes via Beat):
  1. Fetch latest ETH articles from all registered sources (CryptoPanic, …)
  2. Persist new articles to the database (deduplication via UNIQUE constraint)
  3. Call LLM to generate a concise market-sentiment summary
  4. Write summary + raw article list to Redis with a 1-hour TTL
"""

from __future__ import annotations

import asyncio
import json
import logging

import redis
from celery import shared_task
from langchain_core.messages import HumanMessage, SystemMessage
from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from fiserver.brain.llm import ModelTier, get_llm
from fiserver.config import settings
from fiserver.core.data.news import fetch_news
from fiserver.core.data.types import NewsItem
from fiserver.core.storage.models import NewsArticle
from fiserver.workers.constants import (
    NEWS_ARTICLES_TTL,
    NEWS_SUMMARY_TTL,
    REDIS_KEY_ETH_NEWS_ARTICLES,
    REDIS_KEY_ETH_NEWS_SUMMARY,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _build_redis_client() -> redis.Redis:
    return redis.Redis.from_url(settings.redis_url, decode_responses=True)


def _generate_summary(articles: list[NewsItem]) -> str:
    """Call the LLM to produce a market-sentiment summary.

    Falls back to a plain headline list if the OpenAI key is not configured.
    """
    if not articles:
        return "No recent ETH news available."

    headlines = "\n".join(
        f"- [{a.source_name}] {a.title}"
        + (f" (sentiment: {a.sentiment:+.2f})" if a.sentiment is not None else "")
        for a in articles
    )

    if not settings.openai_api_key and not settings.google_api_key and not settings.anthropic_api_key:
        logger.warning("no llm api key set — using raw headlines as summary")
        return f"Latest ETH News Headlines:\n{headlines}"

    llm = get_llm(ModelTier.EFFICIENT, max_tokens=300)

    messages = [
        SystemMessage(
            content=(
                "You are a professional cryptocurrency market analyst. "
                "Summarize the following recent Ethereum (ETH) news headlines "
                "in 2–3 concise sentences. State the overall sentiment "
                "(bullish / bearish / neutral) and highlight the most impactful themes."
            )
        ),
        HumanMessage(content=f"News headlines:\n{headlines}"),
    ]

    response = llm.invoke(messages)
    return str(response.content).strip()


async def _persist_articles(articles: list[NewsItem]) -> None:
    """Upsert articles into the database, ignoring duplicates."""
    if not articles:
        return

    engine = create_async_engine(
        settings.database_url,
        poolclass=NullPool,
        echo=False,
    )
    try:
        factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        async with factory() as session:
            for item in articles:
                existing = await session.scalar(
                    select(NewsArticle).where(
                        NewsArticle.source_id == item.source_id,
                        NewsArticle.external_id == item.external_id,
                    )
                )
                if existing is None:
                    session.add(
                        NewsArticle(
                            source_id=item.source_id,
                            source_name=item.source_name,
                            external_id=item.external_id,
                            title=item.title,
                            url=item.url,
                            published_at=item.published_at,
                            currencies=",".join(item.currencies),
                            sentiment=item.sentiment,
                        )
                    )
            await session.commit()
    finally:
        await engine.dispose()


async def _run_pipeline() -> dict:
    """Async core of the task — fetch, persist, summarize, cache."""
    articles = await fetch_news(currencies=["ETH"], limit=30)

    await _persist_articles(articles)

    summary = _generate_summary(articles)

    r = _build_redis_client()
    r.setex(REDIS_KEY_ETH_NEWS_SUMMARY, NEWS_SUMMARY_TTL, summary)
    r.setex(
        REDIS_KEY_ETH_NEWS_ARTICLES,
        NEWS_ARTICLES_TTL,
        json.dumps([a.model_dump(mode="json") for a in articles]),
    )

    return {
        "articles_fetched": len(articles),
        "summary_length": len(summary),
    }


# ---------------------------------------------------------------------------
# Celery task
# ---------------------------------------------------------------------------

@shared_task(
    name="fiserver.workers.tasks.news.fetch_and_cache_eth_news",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    autoretry_for=(Exception,),
    retry_backoff=True,
)
def fetch_and_cache_eth_news(self) -> dict:
    """Celery task: fetch ETH news, summarize with LLM, cache result in Redis."""
    logger.info("fetch_and_cache_eth_news started (task_id=%s)", self.request.id)
    result = asyncio.run(_run_pipeline())
    logger.info(
        "fetch_and_cache_eth_news done: fetched=%d, summary_len=%d",
        result["articles_fetched"],
        result["summary_length"],
    )
    return result
