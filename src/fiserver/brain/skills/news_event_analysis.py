"""News Event Analysis skill — LLM-powered sentiment scoring and event synthesis.

Unlike the other skills in this package (which are pure algorithmic), this skill
makes two direct LLM calls via structured output:

  1. Batch scoring  — all fetched articles are evaluated in a single call,
                      each receiving a 0–10 impact score.
  2. Event synthesis — the top-N articles and their scores are used as
                       context for a holistic event-landscape analysis.

No LangGraph graph is needed: the pipeline is fully deterministic (fetch →
score → select → synthesise) with no dynamic branching or tool-calling loops.
"""

from __future__ import annotations

from datetime import datetime

import structlog
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from fiserver.brain.llm import ModelTier, get_llm
from fiserver.brain.skills.base import SkillResult
from fiserver.core.data.news import fetch_news
from fiserver.core.data.types import NewsItem

logger = structlog.get_logger(__name__)

# ---------------------------------------------------------------------------
# LLM prompts
# ---------------------------------------------------------------------------

_SCORING_SYSTEM_PROMPT = """\
You are a professional crypto market analyst.

Score each news article for its directional impact on the specified cryptocurrency.
Use the following 0–10 scale:
  0   = extremely bearish  (severe negative catalyst)
  2–3 = mildly bearish
  5   = neutral            (no directional impact)
  7–8 = mildly bullish
  10  = extremely bullish  (strong positive catalyst)

Rules:
- Base your score on the headline content and any provided community sentiment.
- Provide a one-sentence rationale per article.
- Return scores for EVERY article index in the input list.
- Respond strictly as valid JSON matching the requested schema."""

_SYNTHESIS_SYSTEM_PROMPT = """\
You are a professional crypto market analyst specialising in event-driven analysis.

Given a list of scored news articles, synthesise the current event landscape
for the specified cryptocurrency.  Your analysis should:
- Identify the dominant market narrative
- Highlight the top 3–5 most market-moving events
- Surface key risk factors or uncertainties
- Deliver an honest directional bias assessment

Respond strictly as valid JSON matching the requested schema."""

# ---------------------------------------------------------------------------
# Internal structured-output schemas  (prefixed _ = not part of public API)
# ---------------------------------------------------------------------------


class _ArticleScore(BaseModel):
    index: int = Field(description="0-based index of the article in the input list.")
    score: float = Field(ge=0.0, le=10.0, description="Sentiment impact score.")
    rationale: str = Field(description="One-sentence justification for the score.")


class _BatchScoringOutput(BaseModel):
    scores: list[_ArticleScore]


# ---------------------------------------------------------------------------
# Public result types
# ---------------------------------------------------------------------------


class ScoredArticle(BaseModel):
    """A news article enriched with an LLM-generated sentiment score."""

    title: str
    source: str
    url: str
    currencies: list[str]
    published_at: datetime
    score: float = Field(
        ge=0.0,
        le=10.0,
        description="0 = extremely bearish, 10 = extremely bullish.",
    )
    rationale: str = Field(description="One-sentence LLM justification for the score.")


class EventLandscape(BaseModel):
    """LLM-synthesised event landscape for a set of currencies."""

    overall_bias: str = Field(description="'bullish', 'bearish', or 'neutral'.")
    weighted_score: float = Field(
        ge=0.0,
        le=10.0,
        description="Impact-weighted average sentiment score across top articles.",
    )
    key_events: list[str] = Field(
        description="Top 3–5 market-moving events as concise bullet strings."
    )
    risk_factors: list[str] = Field(
        description="Key risks or uncertainties identified in the news."
    )
    narrative: str = Field(
        description="2–3 sentence synthesis of the current event landscape."
    )


class NewsEventAnalysisResult(SkillResult):
    """Full result of the news_event_analysis skill."""

    currencies: list[str]
    articles_fetched: int
    top_articles: list[ScoredArticle]
    event_landscape: EventLandscape

    def to_prompt_str(self) -> str:
        articles_str = "\n".join(
            f"  [{i + 1}] score={a.score:.1f}  {a.title}  [{a.source}]\n"
            f"       {a.rationale}"
            for i, a in enumerate(self.top_articles)
        )
        key_events_str = "\n  - ".join(self.event_landscape.key_events)
        risks_str = "\n  - ".join(self.event_landscape.risk_factors) or "none identified"
        return (
            f"[News Event Analysis: {', '.join(self.currencies)}]\n"
            f"Articles fetched    : {self.articles_fetched}\n"
            f"Overall bias        : {self.event_landscape.overall_bias}"
            f"  (weighted score: {self.event_landscape.weighted_score:.1f}/10)\n"
            f"\nTop {len(self.top_articles)} Articles (by impact):\n{articles_str}\n"
            f"\nKey Events:\n  - {key_events_str}\n"
            f"\nRisk Factors:\n  - {risks_str}\n"
            f"\nEvent Landscape:\n{self.event_landscape.narrative}\n"
            f"\nSummary: {self.summary}"
        )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _format_articles_for_llm(articles: list[NewsItem]) -> str:
    """Render articles as a compact numbered list for the scoring prompt."""
    lines: list[str] = []
    for i, a in enumerate(articles):
        community = f"{a.sentiment:+.2f}" if a.sentiment is not None else "n/a"
        lines.append(
            f"[{i}] currencies={','.join(a.currencies) or 'unknown'}"
            f" | source={a.source_name}"
            f" | community_sentiment={community}"
            f' | title="{a.title}"'
        )
    return "\n".join(lines)




def _compute_weighted_score(articles: list[ScoredArticle]) -> float:
    """Impact-weighted average: articles further from neutral carry more weight."""
    if not articles:
        return 5.0
    # +0.1 prevents zero-weight when score == 5.0 exactly
    weights = [abs(a.score - 5.0) + 0.1 for a in articles]
    return round(
        sum(a.score * w for a, w in zip(articles, weights)) / sum(weights), 2
    )


# ---------------------------------------------------------------------------
# Main skill entry point
# ---------------------------------------------------------------------------


async def run_news_event_analysis(
    currencies: list[str] | None = None,
    fetch_limit: int = 30,
    top_n: int = 10,
) -> NewsEventAnalysisResult:
    """Fetch news, score each article 0–10, select top-N by impact, synthesise.

    Pipeline (all steps run sequentially):
      1. fetch_news()           — pull ``fetch_limit`` articles for ``currencies``
      2. LLM batch scoring      — single structured-output call scores every article
      3. Top-N selection        — sort by |score − 5| (most impactful first), keep top-N
      4. LLM event synthesis    — second structured-output call analyses top-N articles

    Args:
        currencies:   Currency codes to focus on (default: ["ETH"]).
        fetch_limit:  How many articles to fetch before scoring (default: 30).
                      Fetching more improves top-N quality at the cost of a
                      slightly larger scoring prompt.
        top_n:        How many articles to surface in the final result (default: 10).

    Returns:
        NewsEventAnalysisResult with scored articles and event landscape.
    """
    currencies = currencies or ["ETH"]

    # ------------------------------------------------------------------
    # Step 1: fetch
    # ------------------------------------------------------------------
    articles = await fetch_news(currencies=currencies, limit=fetch_limit)
    logger.info(
        "news_event_analysis_fetched",
        count=len(articles),
        currencies=currencies,
    )

    if not articles:
        empty_landscape = EventLandscape(
            overall_bias="neutral",
            weighted_score=5.0,
            key_events=["No articles available for analysis."],
            risk_factors=[],
            narrative="No news articles were found for the requested currencies.",
        )
        return NewsEventAnalysisResult(
            skill_name="news_event_analysis",
            currencies=currencies,
            articles_fetched=0,
            top_articles=[],
            event_landscape=empty_landscape,
            summary="No articles available.",
        )

    # ------------------------------------------------------------------
    # Step 2: batch LLM scoring (single structured-output call)
    # ------------------------------------------------------------------
    article_list_text = _format_articles_for_llm(articles)
    scoring_llm = get_llm(ModelTier.STANDARD).with_structured_output(_BatchScoringOutput)
    scoring_output: _BatchScoringOutput = await scoring_llm.ainvoke(
        [
            SystemMessage(content=_SCORING_SYSTEM_PROMPT),
            HumanMessage(
                content=(
                    f"Score the following {len(articles)} articles for their impact"
                    f" on {', '.join(currencies)}:\n\n{article_list_text}"
                )
            ),
        ]
    )
    logger.info("news_event_scoring_done", scored=len(scoring_output.scores))

    # Map index → score; guard against out-of-range indices from the LLM
    score_map: dict[int, _ArticleScore] = {
        s.index: s
        for s in scoring_output.scores
        if 0 <= s.index < len(articles)
    }

    # ------------------------------------------------------------------
    # Step 3: attach scores and select top-N by impact (|score − 5|)
    # ------------------------------------------------------------------
    scored_pairs: list[tuple[NewsItem, _ArticleScore]] = []
    for i, article in enumerate(articles):
        fallback = _ArticleScore(index=i, score=5.0, rationale="Not scored by LLM.")
        scored_pairs.append((article, score_map.get(i, fallback)))

    scored_pairs.sort(key=lambda x: abs(x[1].score - 5.0), reverse=True)
    top_pairs = scored_pairs[:top_n]

    top_articles = [
        ScoredArticle(
            title=art.title,
            source=art.source_name,
            url=art.url,
            currencies=art.currencies,
            published_at=art.published_at,
            score=sc.score,
            rationale=sc.rationale,
        )
        for art, sc in top_pairs
    ]

    # ------------------------------------------------------------------
    # Step 4: LLM event landscape synthesis
    # ------------------------------------------------------------------
    top_text = "\n".join(
        f"[score={a.score:.1f}] {a.title} ({a.source}) — {a.rationale}"
        for a in top_articles
    )
    synthesis_llm = get_llm(ModelTier.STANDARD).with_structured_output(EventLandscape)
    event_landscape: EventLandscape = await synthesis_llm.ainvoke(
        [
            SystemMessage(content=_SYNTHESIS_SYSTEM_PROMPT),
            HumanMessage(
                content=(
                    f"Currencies: {', '.join(currencies)}\n\n"
                    f"Top {len(top_articles)} articles by sentiment impact:\n\n"
                    f"{top_text}"
                )
            ),
        ]
    )

    # Override LLM's weighted_score with our computed value for consistency
    weighted_score = _compute_weighted_score(top_articles)
    event_landscape = event_landscape.model_copy(
        update={"weighted_score": weighted_score}
    )

    summary = (
        f"Analysed {len(articles)} articles for {', '.join(currencies)}. "
        f"Event bias: {event_landscape.overall_bias}"
        f" (weighted score: {weighted_score:.1f}/10)."
    )

    logger.info(
        "news_event_analysis_done",
        currencies=currencies,
        articles_fetched=len(articles),
        top_n=len(top_articles),
        bias=event_landscape.overall_bias,
        weighted_score=weighted_score,
    )

    return NewsEventAnalysisResult(
        skill_name="news_event_analysis",
        currencies=currencies,
        articles_fetched=len(articles),
        top_articles=top_articles,
        event_landscape=event_landscape,
        summary=summary,
    )
