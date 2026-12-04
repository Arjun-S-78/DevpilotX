"""Project, analysis run summary, and dashboard overview schemas."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from backend.app.schemas.repository import RepositoryResponse


class ProjectCreateRequest(BaseModel):
    """Payload for creating a new DevPilot X project."""

    name: str = Field(min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=2000)
    criticality: Literal["low", "medium", "high", "critical"] = "medium"
    default_branch: str = Field(default="main", min_length=1, max_length=100)


class ProjectUpdateRequest(BaseModel):
    """Payload for updating project settings."""

    name: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=2000)
    criticality: Literal["low", "medium", "high", "critical"] | None = None
    default_branch: str | None = Field(default=None, min_length=1, max_length=100)


class AnalysisRunSummary(BaseModel):
    """Summary of an analysis run for project details and dashboard feeds."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    repository_id: UUID | None
    run_type: str
    status: str
    commit_sha: str | None
    created_at: datetime
    completed_at: datetime | None


class ProjectResponse(BaseModel):
    """Project details returned by project endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str
    description: str | None
    criticality: str
    default_branch: str
    organization_id: UUID
    owner_id: UUID
    created_at: datetime
    updated_at: datetime
    repositories: list[RepositoryResponse] = []
    analysis_runs_count: int = 0


class ProjectDetailResponse(ProjectResponse):
    """Extended project details including recent analysis history."""

    analysis_runs: list[AnalysisRunSummary] = []


class DashboardOverviewResponse(BaseModel):
    """Real backend-computed dashboard overview metrics (no synthetic mock data)."""

    total_projects: int
    repositories_connected: int
    repositories_analyzed: int
    architecture_components: int
    active_analysis_runs: int
    high_risk_changes: int
    affected_business_journeys: int
    risk_distribution: dict[str, int] = {}
    journey_status_counts: dict[str, int] = {}
    recent_analyses: list[AnalysisRunSummary]
