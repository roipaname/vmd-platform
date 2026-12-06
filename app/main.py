"""Application factory: builds and wires everything. Run with:
uv run uvicorn app.main:create_app --factory --reload"""

import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from loguru import logger

from app.api.routes import health, vehicles
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging, correlation_id
from app.db.session import Database


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings
    configure_logging(settings.log_level, settings.json_logs)
    db = Database(settings)
    if settings.auto_create_schema:  # tests/local only; real envs use Alembic
        await db.create_schema()
    app.state.db = db
    logger.info("startup complete", environment=settings.environment)
    yield  # ---- the app serves requests here ----
    await db.dispose()
    logger.info("shutdown complete")


def create_app(settings: Settings | None = None) -> FastAPI:
    app = FastAPI(
        title="Vehicle Master Data Platform",
        version="0.1.0",
        description="Static vehicle data ex factory: golden record, history, audit, lineage.",
        lifespan=lifespan,
    )
    app.state.settings = settings or get_settings()

    @app.middleware("http")
    async def request_context(request: Request, call_next) -> Response:
        cid = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        token = correlation_id.set(cid)
        start = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000, 1)
        response.headers["X-Request-ID"] = cid
        logger.info(
            "request",
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            duration_ms=duration_ms,
        )
        correlation_id.reset(token)
        return response

    register_exception_handlers(app)
    app.include_router(health.router)
    app.include_router(vehicles.router)
    return app
