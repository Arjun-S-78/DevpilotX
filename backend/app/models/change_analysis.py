"""ChangeAnalysis ORM model storing Git change impact runs and explainable risk scores."""

from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, Float, ForeignKey, Index, JSON, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base
from backend.app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class ChangeAnalysis(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Represents a Change Impact Analysis execution against commits, branches, PRs, or diffs."""

    __tablename__ = "change_analyses"
    __table_args__ = (
        Index("ix_change_analyses_project_id", "project_id"),
        Index("ix_change_analyses_risk_category", "risk_category"),
        CheckConstraint(
            "analysis_type IN ('commit', 'branch_compare', 'diff', 'pull_request')",
            name="ck_change_analyses_type",
        ),
        CheckConstraint(
            "risk_category IN ('low', 'medium', 'high', 'critical')",
            name="ck_change_analyses_risk_category",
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
    analysis_run_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("analysis_runs.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_by_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    analysis_type: Mapped[str] = mapped_column(String(32), default="diff", nullable=False)
    base_ref: Mapped[str | None] = mapped_column(String(120), nullable=True)
    head_ref: Mapped[str | None] = mapped_column(String(120), nullable=True)
    commit_sha: Mapped[str | None] = mapped_column(String(64), nullable=True)
    diff_excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)

    risk_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    risk_category: Mapped[str] = mapped_column(String(24), default="low", nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)

    modified_files: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    changed_symbols: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    affected_apis: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    affected_services: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    affected_journeys: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    missing_tests: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    unresolved_dependencies: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    recommended_tests: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    risk_factors: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    ai_summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    findings = relationship("Finding", back_populates="change_analysis", cascade="all, delete-orphan")
