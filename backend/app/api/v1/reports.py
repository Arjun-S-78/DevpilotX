"""Reporting REST endpoints including downloadable JSON and Markdown formats."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import get_current_user
from backend.app.models.user import User
from backend.app.schemas.report import AnalysisReportResponse, ReportListItem
from backend.app.services.report_service import generate_report, list_reports, render_report_markdown

router = APIRouter()


@router.get("", response_model=list[ReportListItem])
def get_reports(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ReportListItem]:
    """List available change-impact and project baseline reports."""
    return list_reports(db, current_user)


@router.get("/{report_id}", response_model=AnalysisReportResponse)
def get_report(
    report_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalysisReportResponse:
    """Retrieve a complete 10-section engineering intelligence report."""
    return generate_report(db, current_user, report_id)


@router.get("/{report_id}/download")
def download_report(
    report_id: UUID,
    format: Literal["markdown", "json"] = Query(default="markdown"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Download an analysis report as Markdown (.md) or JSON (.json)."""
    report = generate_report(db, current_user, report_id)
    if format == "json":
        return Response(
            content=report.model_dump_json(indent=2),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="devpilot-report-{report_id}.json"'},
        )
    markdown_text = render_report_markdown(report)
    return Response(
        content=markdown_text,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="devpilot-report-{report_id}.md"'},
    )
