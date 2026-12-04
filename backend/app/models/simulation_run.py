"""SimulationRun ORM model for approval-gated isolated failure simulations."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, JSON, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base
from backend.app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class SimulationRun(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Tracks controlled Docker Compose failure simulation plans, approvals, and observations."""

    __tablename__ = "simulation_runs"
    __table_args__ = (
        Index("ix_simulation_runs_project_id", "project_id"),
        Index("ix_simulation_runs_status", "status"),
        CheckConstraint(
            "scenario_type IN ('service_unavailable', 'network_latency', 'request_timeout', 'database_unavailable', 'dependency_failure')",
            name="ck_simulation_runs_scenario",
        ),
        CheckConstraint(
            "target_environment = 'isolated_sandbox'",
            name="ck_simulation_runs_sandbox_only",
        ),
        CheckConstraint(
            "approval_status IN ('pending_approval', 'approved', 'rejected')",
            name="ck_simulation_runs_approval",
        ),
        CheckConstraint(
            "status IN ('awaiting_approval', 'running', 'completed', 'skipped_no_docker', 'failed', 'rejected')",
            name="ck_simulation_runs_status",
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
    approved_by_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    scenario_type: Mapped[str] = mapped_column(String(48), nullable=False)
    target_service: Mapped[str] = mapped_column(String(150), nullable=False)
    target_environment: Mapped[str] = mapped_column(String(32), default="isolated_sandbox", nullable=False)
    compose_file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    memory_limit_mb: Mapped[int] = mapped_column(Integer, default=256, nullable=False)
    cpu_limit: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)

    approval_status: Mapped[str] = mapped_column(String(24), default="pending_approval", nullable=False)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="awaiting_approval", nullable=False)
    execution_mode: Mapped[str] = mapped_column(String(48), default="static_prediction_only", nullable=False)

    static_predictions: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    assumptions: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    observed_results: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
