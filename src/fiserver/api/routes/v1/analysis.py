"""Analysis endpoints — trigger LangGraph ETH analysis runs."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from fiserver.api.schemas.analysis import AnalysisRequest, AnalysisResponse
from fiserver.brain.graphs import ETHAnalysisInput, run_eth_analysis
from fiserver.core.storage.db import get_db
from fiserver.core.storage.models import AnalysisRecord

router = APIRouter()


@router.post("/", response_model=AnalysisResponse, summary="Run ETH market analysis")
async def run_analysis(
    req: AnalysisRequest,
    db: AsyncSession = Depends(get_db),
) -> AnalysisResponse:
    """Trigger a full LangGraph analysis run and persist the result."""
    inp = ETHAnalysisInput(
        query=req.query,
        symbol=req.symbol,
        interval=req.interval,
    )
    output = await run_eth_analysis(inp)

    record = AnalysisRecord(
        symbol=req.symbol,
        interval=req.interval,
        conclusion=output.conclusion,
    )
    db.add(record)
    await db.flush()

    return AnalysisResponse(
        symbol=req.symbol,
        interval=req.interval,
        conclusion=output.conclusion,
        record_id=record.id,
    )


@router.get("/history", summary="List past analysis records")
async def list_history(
    symbol: str = "ETHUSDT",
    limit: int = 20,
    db: AsyncSession = Depends(get_db),
) -> list[AnalysisResponse]:
    """Return the most recent analysis records for a symbol.

    TODO: implement with SQLAlchemy select query.
    """
    raise NotImplementedError
