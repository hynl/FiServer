"""Shared data types for the data layer.

Placing types in a separate module breaks the circular-import risk between
news.py and sources/*.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class NewsItem(BaseModel):
    """A single news article fetched from any news source."""

    title: str
    source_id: str = Field(description="Identifier of the news source, e.g. 'cryptopanic'.")
    source_name: str = Field(description="Human-readable source name, e.g. 'CoinDesk'.")
    url: str
    published_at: datetime
    currencies: list[str] = Field(
        default_factory=list,
        description="List of currency codes mentioned, e.g. ['ETH', 'BTC'].",
    )
    summary: str | None = None
    sentiment: float | None = Field(
        default=None,
        description="Sentiment score: -1.0 (very bearish) to 1.0 (very bullish).",
    )
    external_id: str | None = Field(
        default=None, description="Original ID from the source API."
    )
