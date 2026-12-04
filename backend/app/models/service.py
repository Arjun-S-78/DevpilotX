"""Service ORM model representing discovered microservices or logical components."""

from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, Float, ForeignKey, Index, Integer, JSON, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base
from backend.app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class Service(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Represents a service discovered in a project's repositories."""

    __tablename__ = "services"
    __table_args__ = (
        UniqueConstraint("project_id", "service_key", name="uq_services_project_key"),
        Index("ix_services_project_id", "project_id"),
        Index("ix_services_repository_id", "repository_id"),
        CheckConstraint(
            "service_type IN ('api', 'library', 'external', 'database')",
            name="ck_services_type",
        ),
        CheckConstraint(
            "evidence_type IN ('STATIC_INFERRED', 'TEST_VERIFIED', 'AI_SUGGESTED')",
            name="ck_services_evidence_type",
        ),
    )

    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    repository_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("repositories.id", ondelete="SET NULL"),
        nullable=True,
    )
    service_key: Mapped[str] = mapped_column(String(150), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    service_type: Mapped[str] = mapped_column(String(32), default="api", nullable=False)
    root_path: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    entry_file: Mapped[str | None] = mapped_column(String(500), nullable=True)
    line_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    evidence_type: Mapped[str] = mapped_column(String(32), default="STATIC_INFERRED", nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
