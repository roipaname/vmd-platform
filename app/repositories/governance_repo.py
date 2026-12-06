"""Append-only writers for audit and lineage. Nothing here ever updates or deletes."""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import correlation_id
from app.models import AuditLog, LineageEvent


class GovernanceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def audit(
        self,
        *,
        entity_type: str,
        entity_id: str,
        action: str,
        actor: str,
        before: dict[str, Any] | None = None,
        after: dict[str, Any] | None = None,
    ) -> None:
        self.session.add(
            AuditLog(
                entity_type=entity_type,
                entity_id=entity_id,
                action=action,
                actor=actor,
                correlation_id=correlation_id.get(),  # same id as the request's logs
                before=before,
                after=after,
            )
        )

    def lineage(
        self,
        *,
        vin: str,
        source_system: str,
        operation: str,
        job_id: uuid.UUID | None = None,
        source_record_id: str | None = None,
        notes: list[str] | None = None,
    ) -> None:
        self.session.add(
            LineageEvent(
                vin=vin,
                source_system=source_system,
                operation=operation,
                job_id=job_id,
                source_record_id=source_record_id,
                notes=notes or [],
            )
        )

    async def audit_for(self, entity_type: str, entity_id: str) -> list[AuditLog]:
        stmt = (
            select(AuditLog)
            .where(AuditLog.entity_type == entity_type, AuditLog.entity_id == entity_id)
            .order_by(AuditLog.at)
        )
        return list(await self.session.scalars(stmt))

    async def lineage_for(self, vin: str) -> list[LineageEvent]:
        stmt = select(LineageEvent).where(LineageEvent.vin == vin).order_by(LineageEvent.at)
        return list(await self.session.scalars(stmt))

    async def flush(self) -> None:
        await self.session.flush()
