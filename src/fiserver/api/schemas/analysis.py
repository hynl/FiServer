"""Request and response schemas for analysis endpoints."""

from __future__ import annotations

from pydantic import BaseModel, Field


class AnalysisRequest(BaseModel):
    query: str = Field(
        default="Analyze the current ETH market trend and give me a directional bias.",
        description="Natural language question or task for the analysis agent.",
    )
    symbol: str = Field(default="ETHUSDT", description="Trading pair symbol.")
    interval: str = Field(
        default="4h",
        description="Candlestick interval (1m, 5m, 15m, 1h, 4h, 1d).",
    )


class AnalysisResponse(BaseModel):
    symbol: str
    interval: str
    conclusion: str = Field(description="LLM-generated analysis conclusion.")
    record_id: int | None = Field(
        default=None, description="ID of the persisted analysis record."
    )
