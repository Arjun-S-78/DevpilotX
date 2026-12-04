"""ContractTest ORM model for OpenAPI contract ingestion, comparisons, and isolated tests."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, JSON, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base
from backend.app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class ContractTest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Stores OpenAPI specifications, schema comparisons, and isolated contract test results."""

    __tablename__ = "contract_tests"
    __table_args__ = (
        Index("ix_contract_tests_project_id", "project_id"),
        Index("ix_contract_tests_status", "status"),
        CheckConstraint(
            "status IN ('ingested', 'breaking', 'compatible', 'passed', 'failed')",
            name="ck_contract_tests_status",
        ),
        CheckConstraint(
            "evidence_method IN ('STATIC_INFERRED', 'TEST_VERIFIED', 'AI_SUGGESTED')",
            name="ck_contract_tests_evidence_method",
        ),
    )

    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    created_by_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    service_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    spec_format: Mapped[str] = mapped_column(String(16), default="yaml", nullable=False)
    base_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    target_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    base_spec_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    target_spec_text: Mapped[str] = mapped_column(Text, nullable=False)

    status: Mapped[str] = mapped_column(String(24), default="ingested", nullable=False)
    is_breaking: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    breaking_changes: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    compatibility_warnings: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    affected_consumers: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    recommended_tests: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    execution_results: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)

    evidence_method: Mapped[str] = mapped_column(String(32), default="STATIC_INFERRED", nullable=False)
    last_executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
