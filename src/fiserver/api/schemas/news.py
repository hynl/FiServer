"""Request and response schemas for news analysis endpoints."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class NewsEventRequest(BaseModel):
    currencies: list[str] = Field(
        default=["ETH"],
        description="Currency codes to analyse, e.g. ['ETH', 'BTC'].",
    )
    fetch_limit: int = Field(
        default=30,
        ge=1,
        le=100,
        description="Max articles to fetch before LLM scoring.",
    )
    top_n: int = Field(
        default=10,
        ge=1,
        le=30,
        description="How many top-impact articles to include in the result.",
    )


class ScoredArticleOut(BaseModel):
    title: str
    source: str
    url: str
    currencies: list[str]
    published_at: datetime
    score: float = Field(description="0 = extremely bearish, 10 = extremely bullish.")
    rationale: str = Field(description="One-sentence LLM justification for the score.")


class EventLandscapeOut(BaseModel):
    overall_bias: str = Field(description="'bullish', 'bearish', or 'neutral'.")
    weighted_score: float = Field(description="Impact-weighted average sentiment score.")
    key_events: list[str] = Field(description="Top 3–5 market-moving events.")
    risk_factors: list[str] = Field(description="Key risks or uncertainties identified.")
    narrative: str = Field(description="2–3 sentence synthesis of the event landscape.")


class NewsEventResponse(BaseModel):
    currencies: list[str]
    articles_fetched: int
    top_articles: list[ScoredArticleOut]
    event_landscape: EventLandscapeOut
    summary: str
