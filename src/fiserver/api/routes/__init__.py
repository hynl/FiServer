"""API route registrations."""

from fastapi import APIRouter

from fiserver.api.routes.v1 import analysis, news

router = APIRouter()
router.include_router(analysis.router, prefix="/v1/analysis", tags=["analysis"])
router.include_router(news.router, prefix="/v1/news", tags=["news"])
