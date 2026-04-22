"""Abstract base class for all news sources."""

from __future__ import annotations

from abc import ABC, abstractmethod

from fiserver.core.data.types import NewsItem


class NewsSource(ABC):
    """Contract that every news source adapter must implement.

    To add a new source:
    1. Create a new file under sources/ (e.g. newsapi.py).
    2. Subclass NewsSource and implement fetch().
    3. Decorate with @register_source("<your_source_id>").
    """

    source_id: str

    @abstractmethod
    async def fetch(
        self,
        currencies: list[str],
        limit: int = 20,
    ) -> list[NewsItem]:
        """Fetch the latest articles for the given currency symbols.

        Args:
            currencies: List of currency codes to filter by, e.g. ["ETH"].
            limit: Maximum number of articles to return.

        Returns:
            List of NewsItem sorted by published_at descending.
        """
