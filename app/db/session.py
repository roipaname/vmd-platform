"""Async engine + session factory, owned by the app (not a module global)."""

from collections.abc import AsyncIterator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings
from app.db.base import Base


class Database:
    def __init__(self, settings: Settings) -> None:
        kwargs: dict = {"echo": False, "pool_pre_ping": True}
        if settings.database_url.startswith("postgresql"):
            kwargs |= {"pool_size": 10, "max_overflow": 5}
        self.engine = create_async_engine(settings.database_url, **kwargs)
        self.sessionmaker = async_sessionmaker(self.engine, expire_on_commit=False)

    async def create_schema(self) -> None:
        """Tests only. Real environments use Alembic."""
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def ping(self) -> bool:
        async with self.engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True

    async def session(self) -> AsyncIterator[AsyncSession]:
        async with self.sessionmaker() as session:
            yield session

    async def dispose(self) -> None:
        await self.engine.dispose()

    async def drop_schema(self) -> None:
        """Tests only: wipe all tables so the next test starts clean."""
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
