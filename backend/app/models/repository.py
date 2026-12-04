"""Repository ORM model."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base
from backend.app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class Repository(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Read-only source repository connected to a DevPilot X project."""

    __tablename__ = "repositories"
    __table_args__ = (
        Index("ix_repositories_project_id", "project_id"),
        CheckConstraint("provider IN ('github', 'local', 'git')", name="ck_repositories_provider"),
        CheckConstraint(
            "connection_status IN ('pending', 'connected', 'error')",
            name="ck_repositories_connection_status",
        ),
        CheckConstraint("access_mode = 'read_only'", name="ck_repositories_read_only"),
    )

    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    provider: Mapped[str] = mapped_column(String(32), default="github", nullable=False)
    repo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    local_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    default_branch: Mapped[str] = mapped_column(String(100), default="main", nullable=False)
    access_mode: Mapped[str] = mapped_column(String(24), default="read_only", nullable=False)
    connection_status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False)
    last_commit_sha: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    project = relationship("Project", back_populates="repositories")
    analysis_runs = relationship("AnalysisRun", back_populates="repository", cascade="all, delete-orphan")
