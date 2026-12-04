"""Dependency ORM model storing architecture graph edges and supporting evidence."""

from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, Float, ForeignKey, Index, Integer, JSON, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base
from backend.app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class Dependency(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Directed relationship edge in the project's NetworkX architecture graph."""

    __tablename__ = "dependencies"
    __table_args__ = (
        Index("ix_dependencies_project_id", "project_id"),
        Index("ix_dependencies_source_node_id", "source_node_id"),
        Index("ix_dependencies_target_node_id", "target_node_id"),
        Index("ix_dependencies_relationship_type", "relationship_type"),
        CheckConstraint(
            "evidence_type IN ('STATIC_INFERRED', 'TEST_VERIFIED', 'AI_SUGGESTED')",
            name="ck_dependencies_evidence_type",
        ),
    )

    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_node_id: Mapped[str] = mapped_column(String(500), nullable=False)
    target_node_id: Mapped[str] = mapped_column(String(500), nullable=False)
    source_label: Mapped[str] = mapped_column(String(255), nullable=False)
    target_label: Mapped[str] = mapped_column(String(255), nullable=False)
    source_type: Mapped[str] = mapped_column(String(48), nullable=False)
    target_type: Mapped[str] = mapped_column(String(48), nullable=False)
    relationship_type: Mapped[str] = mapped_column(String(48), nullable=False)
    evidence_type: Mapped[str] = mapped_column(String(32), default="STATIC_INFERRED", nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    line_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
