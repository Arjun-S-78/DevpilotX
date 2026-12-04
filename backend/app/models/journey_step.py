"""JourneyStep ORM model mapping business journey steps to code evidence."""

from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, Float, ForeignKey, Index, Integer, JSON, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base
from backend.app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class JourneyStep(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Single step in an ImpactTwin business journey linked to endpoints and code symbols."""

    __tablename__ = "journey_steps"
    __table_args__ = (
        Index("ix_journey_steps_journey_id", "journey_id"),
        Index("ix_journey_steps_project_id", "project_id"),
        Index("ix_journey_steps_endpoint_id", "endpoint_id"),
        CheckConstraint(
            "mapping_status IN ('MAPPED', 'UNMAPPED', 'BROKEN', 'UNVERIFIED')",
            name="ck_journey_steps_mapping_status",
        ),
        CheckConstraint(
            "evidence_method IN ('STATIC_INFERRED', 'TEST_VERIFIED', 'AI_SUGGESTED')",
            name="ck_journey_steps_evidence_method",
        ),
    )

    journey_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("journeys.id", ondelete="CASCADE"),
        nullable=False,
    )
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    expected_endpoint: Mapped[str] = mapped_column(String(500), nullable=False)
    expected_http_method: Mapped[str | None] = mapped_column(String(16), nullable=True)
    expected_service: Mapped[str | None] = mapped_column(String(150), nullable=True)
    mapping_status: Mapped[str] = mapped_column(String(24), default="UNVERIFIED", nullable=False)
    endpoint_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("endpoints.id", ondelete="SET NULL"),
        nullable=True,
    )
    symbol_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("code_symbols.id", ondelete="SET NULL"),
        nullable=True,
    )
    service_key: Mapped[str | None] = mapped_column(String(150), nullable=True)
    file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    line_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    evidence_method: Mapped[str] = mapped_column(String(32), default="STATIC_INFERRED", nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    evidence_details: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    journey = relationship("Journey", back_populates="steps")
