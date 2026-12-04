"""SourceFile ORM model for indexed repository files."""

from typing import Any
from uuid import UUID

from sqlalchemy import ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base
from backend.app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class SourceFile(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Represents a classified source file discovered inside a connected repository."""

    __tablename__ = "source_files"
    __table_args__ = (
        UniqueConstraint("repository_id", "file_path", name="uq_source_files_repo_path"),
        Index("ix_source_files_project_id", "project_id"),
        Index("ix_source_files_repository_id", "repository_id"),
        Index("ix_source_files_language", "language"),
    )

    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    repository_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
    )
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    language: Mapped[str] = mapped_column(String(48), nullable=False)
    file_type: Mapped[str] = mapped_column(String(32), nullable=False)
    line_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    content_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    parse_errors: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)

    symbols = relationship("CodeSymbol", back_populates="source_file", cascade="all, delete-orphan")
    endpoints = relationship("Endpoint", back_populates="source_file", cascade="all, delete-orphan")
