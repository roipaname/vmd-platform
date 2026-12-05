"""Batch jobs and the quarantine (dead-letter) table for records that failed validation."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPk, utcnow


class IngestionJob(UUIDPk, Base):
    __tablename__ = "ingestion_jobs"

    source_system: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="PENDING")  # RUNNING, DONE, FAILED
    idempotency_key: Mapped[str | None] = mapped_column(String(100), unique=True)
    total: Mapped[int] = mapped_column(default=0)
    created: Mapped[int] = mapped_column(default=0)
    updated: Mapped[int] = mapped_column(default=0)
    unchanged: Mapped[int] = mapped_column(default=0)
    rejected: Mapped[int] = mapped_column(default=0)
    report: Mapped[dict[str, Any] | None]  # e.g. migration reconciliation
    error: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    started_at: Mapped[datetime | None]
    finished_at: Mapped[datetime | None]


class QuarantineRecord(UUIDPk, Base):
    __tablename__ = "quarantine_records"

    job_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("ingestion_jobs.id", ondelete="SET NULL"), index=True
    )
    source_system: Mapped[str] = mapped_column(String(20))
    source_record_id: Mapped[str | None] = mapped_column(String(64))
    payload: Mapped[dict[str, Any]]  # the ORIGINAL raw record, untouched
    issues: Mapped[list[Any]]  # [{"field":..., "code":..., "message":...}]
    status: Mapped[str] = mapped_column(String(20), default="OPEN", index=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    resolved_at: Mapped[datetime | None]
