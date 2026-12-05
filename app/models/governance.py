"""Who changed what (audit) and where data came from (lineage). Both append-only."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPk, utcnow


class AuditLog(UUIDPk, Base):
    __tablename__ = "audit_log"

    entity_type: Mapped[str] = mapped_column(String(30))  # "vehicle", "ai_suggestion"
    entity_id: Mapped[str] = mapped_column(String(64))  # VIN or UUID as text
    action: Mapped[str] = mapped_column(String(20))  # CREATE, UPDATE, MERGE, APPROVE
    actor: Mapped[str] = mapped_column(String(100))  # human or "system:ingestion"
    correlation_id: Mapped[str | None] = mapped_column(String(64))
    before: Mapped[dict[str, Any] | None]
    after: Mapped[dict[str, Any] | None]
    at: Mapped[datetime] = mapped_column(default=utcnow)

    __table_args__ = (Index("ix_audit_entity", "entity_type", "entity_id", "at"),)


class LineageEvent(UUIDPk, Base):
    __tablename__ = "lineage_events"

    vin: Mapped[str] = mapped_column(String(17), index=True)
    source_system: Mapped[str] = mapped_column(String(20))  # IG_DOM, CDH, VDWH, MANUAL
    source_record_id: Mapped[str | None] = mapped_column(String(64))
    job_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    operation: Mapped[str] = mapped_column(String(30))  # CREATED, UPDATED, UNCHANGED...
    notes: Mapped[list[Any]] = mapped_column(default=list)  # from normalize_record()
    at: Mapped[datetime] = mapped_column(default=utcnow)
