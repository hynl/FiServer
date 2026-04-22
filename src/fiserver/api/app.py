"""FastAPI application factory and entry point."""

from __future__ import annotations

import structlog
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from fiserver.api.routes import router
from fiserver.config import settings
from fiserver.core.storage.db import init_db

logger = structlog.get_logger(__name__)


def create_app() -> FastAPI:
    app = FastAPI(
        title="FiServer API",
        description="Financial analysis server — ETH pattern, volume, price analysis",
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(router, prefix="/api")

    @app.on_event("startup")
    async def on_startup() -> None:
        await init_db()
        logger.info("fiserver_api_started", port=settings.api_port)

    @app.get("/health", tags=["health"])
    async def health() -> dict:
        return {"status": "ok"}

    return app


app = create_app()


def main() -> None:
    uvicorn.run(
        "fiserver.api.app:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.app_debug,
    )


if __name__ == "__main__":
    main()
