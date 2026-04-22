"""Brain skills — composite operations built on top of core capabilities.

Skills come in two flavours:

Algorithmic skills  — pure async functions with no LLM dependency; fast and
                      deterministic (market_snapshot, technical_analysis,
                      news_sentiment).

LLM-powered skills  — make direct LangChain LLM calls for tasks that require
                      language reasoning (news_event_analysis).  They still
                      have no dependency on LangChain *agent infrastructure*
                      (no @tool, no StateGraph, no ToolNode).

Both flavours are consumed by wrapping them in ``brain/tools.py`` (LangChain
@tool) and ``mcp/server.py`` (@mcp.tool) respectively.
"""

from fiserver.brain.skills.market_snapshot import MarketSnapshotResult, run_market_snapshot
from fiserver.brain.skills.news_event_analysis import (
    EventLandscape,
    NewsEventAnalysisResult,
    ScoredArticle,
    run_news_event_analysis,
)
from fiserver.brain.skills.news_sentiment import NewsSentimentScanResult, run_news_sentiment_scan
from fiserver.brain.skills.technical_analysis import (
    TechnicalDeepDiveResult,
    run_technical_deep_dive,
)

__all__ = [
    # algorithmic skills
    "run_market_snapshot",
    "run_technical_deep_dive",
    "run_news_sentiment_scan",
    "MarketSnapshotResult",
    "TechnicalDeepDiveResult",
    "NewsSentimentScanResult",
    # LLM-powered skills
    "run_news_event_analysis",
    "NewsEventAnalysisResult",
    "ScoredArticle",
    "EventLandscape",
]
