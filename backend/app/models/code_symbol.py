"""CodeSymbol ORM model storing extracted functions, classes, imports, HTTP and DB calls."""

from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, Float, ForeignKey, Index, Integer, JSON, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base
from backend.app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class CodeSymbol(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Represents a statically extracted symbol or call site with source location evidence."""

    __tablename__ = "code_symbols"
    __table_args__ = (
        Index("ix_code_symbols_project_id", "project_id"),
        Index("ix_code_symbols_repository_id", "repository_id"),
        Index("ix_code_symbols_source_file_id", "source_file_id"),
        Index("ix_code_symbols_symbol_type", "symbol_type"),
        Index("ix_code_symbols_name", "name"),
        CheckConstraint(
            "analysis_method IN ('STATIC_INFERRED', 'TEST_VERIFIED', 'AI_SUGGESTED')",
            name="ck_code_symbols_analysis_method",
        ),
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
    source_file_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("source_files.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    qualified_name: Mapped[str] = mapped_column(String(500), nullable=False)
    symbol_type: Mapped[str] = mapped_column(String(48), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    line_number: Mapped[int] = mapped_column(Integer, nullable=False)
    end_line_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    signature: Mapped[str | None] = mapped_column(Text, nullable=True)
    docstring: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    analysis_method: Mapped[str] = mapped_column(String(32), default="STATIC_INFERRED", nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), default="inferred", nullable=False)

    source_file = relationship("SourceFile", back_populates="symbols")
