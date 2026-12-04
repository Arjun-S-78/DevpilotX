"""Finding ORM model implementing DevPilot X's Evidence and Trust System."""

from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, Float, ForeignKey, Index, Integer, JSON, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base
from backend.app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class Finding(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Evidence-backed impact, contract, or verification finding."""

    __tablename__ = "findings"
    __table_args__ = (
        Index("ix_findings_project_id", "project_id"),
        Index("ix_findings_change_analysis_id", "change_analysis_id"),
        Index("ix_findings_severity", "severity"),
        CheckConstraint(
            "severity IN ('low', 'medium', 'high', 'critical')",
            name="ck_findings_severity",
        ),
        CheckConstraint(
            "analysis_method IN ('STATIC_INFERRED', 'TEST_VERIFIED', 'AI_SUGGESTED')",
            name="ck_findings_analysis_method",
        ),
    )

    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    change_analysis_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("change_analyses.id", ondelete="CASCADE"),
        nullable=False,
    )

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(24), default="medium", nullable=False)
    category: Mapped[str] = mapped_column(String(48), nullable=False)
    evidence_source: Mapped[str] = mapped_column(String(120), nullable=False)
    file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    line_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.8, nullable=False)
    analysis_method: Mapped[str] = mapped_column(String(32), default="STATIC_INFERRED", nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), default="inferred", nullable=False)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    change_analysis = relationship("ChangeAnalysis", back_populates="findings")
