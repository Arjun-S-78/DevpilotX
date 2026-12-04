"""Endpoint ORM model for FastAPI/Starlette routes detected via AST."""

from uuid import UUID

from sqlalchemy import CheckConstraint, Float, ForeignKey, Index, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base
from backend.app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class Endpoint(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Represents an HTTP API endpoint extracted from repository source files."""

    __tablename__ = "endpoints"
    __table_args__ = (
        Index("ix_endpoints_project_id", "project_id"),
        Index("ix_endpoints_repository_id", "repository_id"),
        Index("ix_endpoints_path", "path"),
        Index("ix_endpoints_http_method", "http_method"),
        CheckConstraint(
            "analysis_method IN ('STATIC_INFERRED', 'TEST_VERIFIED', 'AI_SUGGESTED')",
            name="ck_endpoints_analysis_method",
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
    symbol_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("code_symbols.id", ondelete="SET NULL"),
        nullable=True,
    )
    http_method: Mapped[str] = mapped_column(String(16), nullable=False)
    path: Mapped[str] = mapped_column(String(500), nullable=False)
    handler_name: Mapped[str] = mapped_column(String(255), nullable=False)
    router_prefix: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    line_number: Mapped[int] = mapped_column(Integer, nullable=False)
    end_line_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    analysis_method: Mapped[str] = mapped_column(String(32), default="STATIC_INFERRED", nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)

    source_file = relationship("SourceFile", back_populates="endpoints")
