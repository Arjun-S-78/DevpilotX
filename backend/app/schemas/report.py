"""Pydantic schemas for comprehensive downloadable engineering analysis reports."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel


class ReportListItem(BaseModel):
    """Index entry for available project and change-impact reports."""

    report_id: UUID
    report_type: str  # change_analysis, project
    title: str
    project_id: UUID
    project_name: str
    risk_score: float | None = None
    risk_category: str | None = None
    created_at: datetime


class AnalysisReportResponse(BaseModel):
    """Comprehensive 10-section engineering intelligence report."""

    report_id: UUID
    report_type: str
    generated_at: datetime
    project_overview: dict[str, Any]
    architecture_summary: dict[str, Any]
    changed_components: dict[str, Any]
    affected_services: list[str]
    affected_apis: list[dict[str, Any]]
    affected_business_journeys: list[dict[str, Any]]
    risk_assessment: dict[str, Any]
    evidence: list[dict[str, Any]]
    recommended_tests: list[dict[str, Any]]
    unresolved_dependencies: list[dict[str, Any]]
