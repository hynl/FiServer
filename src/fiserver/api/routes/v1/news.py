"""News analysis endpoints — LLM-powered event scoring and landscape synthesis."""

from __future__ import annotations

from fastapi import APIRouter

from fiserver.api.schemas.news import (
    EventLandscapeOut,
    NewsEventRequest,
    NewsEventResponse,
    ScoredArticleOut,
)
from fiserver.brain.skills import run_news_event_analysis

router = APIRouter()


@router.post(
    "/event-analysis",
    response_model=NewsEventResponse,
    summary="Run LLM news event analysis",
)
async def run_news_event(req: NewsEventRequest) -> NewsEventResponse:
    """Fetch news articles, score each on a 0–10 sentiment scale, surface the
    most impactful top-N, and synthesise a holistic event landscape.

    Scoring scale: 0 = extremely bearish, 5 = neutral, 10 = extremely bullish.
    Articles are ranked by |score − 5| so the most directionally significant
    headlines appear first regardless of bias direction.

    This endpoint makes two LLM calls internally:
    - One batch structured-output call to score all fetched articles.
    - One structured-output call to synthesise the event landscape from top-N.
    """
    result = await run_news_event_analysis(
        currencies=req.currencies,
        fetch_limit=req.fetch_limit,
        top_n=req.top_n,
    )

    return NewsEventResponse(
        currencies=result.currencies,
        articles_fetched=result.articles_fetched,
        top_articles=[
            ScoredArticleOut(
                title=a.title,
                source=a.source,
                url=a.url,
                currencies=a.currencies,
                published_at=a.published_at,
                score=a.score,
                rationale=a.rationale,
            )
            for a in result.top_articles
        ],
        event_landscape=EventLandscapeOut(
            overall_bias=result.event_landscape.overall_bias,
            weighted_score=result.event_landscape.weighted_score,
            key_events=result.event_landscape.key_events,
            risk_factors=result.event_landscape.risk_factors,
            narrative=result.event_landscape.narrative,
        ),
        summary=result.summary,
    )
