"""FastAPI dependencies: the request-time equivalent of pytest fixtures."""

import secrets
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass

from fastapi import Depends, Request, Security
from fastapi.security import APIKeyHeader
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import ForbiddenError, UnauthorizedError
from app.services.vehicle_service import VehicleService

ROLE_RANK = {"reader": 1, "steward": 2, "admin": 3}

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)  # adds "Authorize" in /docs


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """One session per request. Closed (and rolled back if uncommitted) afterwards."""
    async with request.app.state.db.sessionmaker() as session:
        yield session


def get_vehicle_service(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> VehicleService:
    return VehicleService(session, settings.source_priority)


@dataclass(frozen=True)
class Principal:
    name: str  # recorded as the actor in audit_log
    role: str


def get_principal(
    api_key: str | None = Security(api_key_header),
    settings: Settings = Depends(get_settings),
) -> Principal:
    if not api_key:
        raise UnauthorizedError("Missing X-API-Key header")
    for known_key, role in settings.api_keys.items():
        # constant-time comparison: no timing side-channel on the key
        if secrets.compare_digest(api_key.encode(), known_key.encode()):
            return Principal(name=f"apikey:{role}", role=role)
    raise UnauthorizedError("Invalid API key")


def require_role(minimum: str) -> Callable[..., Principal]:
    def checker(principal: Principal = Depends(get_principal)) -> Principal:
        if ROLE_RANK[principal.role] < ROLE_RANK[minimum]:
            raise ForbiddenError(f"Requires role '{minimum}' or higher")
        return principal

    return checker
