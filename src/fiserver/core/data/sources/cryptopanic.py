"""CryptoPanic news source adapter.

API docs: https://cryptopanic.com/developers/api/
Free tier endpoint : /api/free/v1/posts/
Pro tier endpoint  : /api/v1/posts/
"""

from __future__ import annotations

import structlog
from tenacity import retry, stop_after_attempt, wait_exponential

import httpx

from fiserver.config import settings
from fiserver.core.data.sources.base import NewsSource
from fiserver.core.data.sources.registry import register_source
from fiserver.core.data.types import NewsItem

logger = structlog.get_logger(__name__)

_FREE_BASE_URL = "https://cryptopanic.com/api/free/v1/posts/"
_PRO_BASE_URL = "https://cryptopanic.com/api/v1/posts/"


def _sentiment_from_votes(votes: dict) -> float | None:
    """Derive a [-1, 1] sentiment score from CryptoPanic vote counts."""
    positive = votes.get("positive", 0) + votes.get("liked", 0)
    negative = votes.get("negative", 0) + votes.get("disliked", 0)
    total = positive + negative
    if total == 0:
        return None
    return round((positive - negative) / total, 4)


@register_source("cryptopanic")
class CryptoPanicSource(NewsSource):
    source_id = "cryptopanic"

    def _base_url(self) -> str:
        return _FREE_BASE_URL if settings.cryptopanic_use_free_tier else _PRO_BASE_URL

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    async def fetch(
        self,
        currencies: list[str],
        limit: int = 20,
    ) -> list[NewsItem]:
        """Fetch latest news from CryptoPanic for the given currencies."""
        if not settings.cryptopanic_api_key:
            logger.warning("cryptopanic_api_key_not_set")
            return []

        params: dict = {
            "auth_token": settings.cryptopanic_api_key,
            "currencies": ",".join(currencies),
            "kind": "news",
            "public": "true",
        }

        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(self._base_url(), params=params)
            response.raise_for_status()
            data = response.json()

        raw_results: list[dict] = data.get("results", [])
        items: list[NewsItem] = []

        for raw in raw_results[:limit]:
            source_info = raw.get("source") or {}
            votes = raw.get("votes") or {}
            currency_codes = [c["code"] for c in raw.get("currencies") or []]

            items.append(
                NewsItem(
                    title=raw["title"],
                    source_id=self.source_id,
                    source_name=source_info.get("title", "CryptoPanic"),
                    url=raw.get("url", ""),
                    published_at=raw["published_at"],
                    currencies=currency_codes,
                    sentiment=_sentiment_from_votes(votes),
                    external_id=str(raw.get("id", "")),
                )
            )

        logger.info(
            "cryptopanic_fetch_done",
            currencies=currencies,
            fetched=len(items),
        )
        return items
