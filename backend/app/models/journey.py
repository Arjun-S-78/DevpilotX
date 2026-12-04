"""Journey ORM model for ImpactTwin Business Journey Digital Twins."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base
from backend.app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class Journey(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Represents a business journey tracked by ImpactTwin."""

    __tablename__ = "journeys"
    __table_args__ = (
        Index("ix_journeys_project_id", "project_id"),
        Index("ix_journeys_status", "status"),
        CheckConstraint("criticality IN ('low', 'medium', 'high', 'critical')", name="ck_journeys_criticality"),
        CheckConstraint("definition_source IN ('ui', 'yaml', 'ai_suggested')", name="ck_journeys_source"),
        CheckConstraint("status IN ('mapped', 'unmapped', 'broken', 'unverified')", name="ck_journeys_status"),
        CheckConstraint(
            "approval_status IN ('approved', 'pending_approval', 'rejected')",
            name="ck_journeys_approval",
        ),
        CheckConstraint(
            "evidence_method IN ('STATIC_INFERRED', 'TEST_VERIFIED', 'AI_SUGGESTED')",
            name="ck_journeys_evidence_method",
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
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    criticality: Mapped[str] = mapped_column(String(24), default="medium", nullable=False)
    definition_source: Mapped[str] = mapped_column(String(24), default="ui", nullable=False)
    yaml_content: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="unverified", nullable=False)
    is_ai_suggested: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approval_status: Mapped[str] = mapped_column(String(24), default="approved", nullable=False)
    approved_by_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    evidence_method: Mapped[str] = mapped_column(String(32), default="STATIC_INFERRED", nullable=False)
    last_validated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    steps = relationship(
        "JourneyStep",
        back_populates="journey",
        cascade="all, delete-orphan",
        order_by="JourneyStep.step_order.asc()",
    )
