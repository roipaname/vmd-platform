"""Shared fixtures. pytest loads this file automatically for every test."""

import os

import httpx
import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import app.models  # noqa: F401  (register tables)
from app.core.config import Settings
from app.db.base import Base
from app.main import create_app


@pytest.fixture
async def session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with async_sessionmaker(engine, expire_on_commit=False)() as s:
        yield s
    await engine.dispose()


# ---- API fixtures (step 5) ---------------------------------------------------
@pytest.fixture
async def app(tmp_path):
    """A real app with its lifespan running. Uses Postgres if VMD_TEST_DATABASE_URL
    is set, otherwise a throwaway SQLite file."""
    url = os.getenv("VMD_TEST_DATABASE_URL") or f"sqlite+aiosqlite:///{tmp_path}/test.db"
    settings = Settings(
        database_url=url, auto_create_schema=True, json_logs=False, log_level="WARNING"
    )
    application = create_app(settings)
    async with application.router.lifespan_context(application):  # runs startup
        yield application
        await application.state.db.drop_schema()  # clean slate for the next test
    # leaving the block runs shutdown


@pytest.fixture
async def client(app):
    transport = httpx.ASGITransport(app=app)  # calls the app in-process, no network
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
