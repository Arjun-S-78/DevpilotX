"""Pydantic schemas for Change Impact Analysis, risk breakdown, and evidence findings."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ChangeAnalysisCreateRequest(BaseModel):
    """Trigger a Change Impact Analysis from a unified diff, commit, branch compare, or PR."""

    project_id: UUID
    repository_id: UUID | None = None
    title: str = Field(default="Change Impact Analysis", min_length=2, max_length=200)
    analysis_type: Literal["commit", "branch_compare", "diff", "pull_request"] = "diff"
    diff_text: str | None = None
    base_ref: str | None = Field(default=None, max_length=120)
    head_ref: str | None = Field(default=None, max_length=120)
    commit_sha: str | None = Field(default=None, max_length=64)
    include_ai_summary: bool = False

    @model_validator(mode="after")
    def validate_diff_source(self):
        """Require diff_text or a repository reference when analyzing commits/branches."""
        if self.diff_text and self.diff_text.strip():
            return self
        if not self.repository_id:
            raise ValueError("Provide either diff_text or a repository_id to read git changes.")
        if self.analysis_type in {"branch_compare", "pull_request"} and (not self.base_ref or not self.head_ref):
            raise ValueError("base_ref and head_ref are required when comparing branches or pull requests.")
        return self


class FindingResponse(BaseModel):
    """Evidence-backed impact finding obeying the DevPilot X trust contract."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    change_analysis_id: UUID
    title: str
    description: str
    severity: str
    category: str
    evidence_source: str
    file_path: str | None
    line_number: int | None
    confidence: float
    analysis_method: str
    verification_status: str
    metadata_json: dict[str, Any] | None = None
    created_at: datetime


class RiskFactorResponse(BaseModel):
    """Explainable weighted component of the 0-100 risk score."""

    name: str
    weight: float
    available: bool
    raw_score: float | None
    normalized_weight: float
    weighted_contribution: float
    explanation: str


class ChangeAnalysisResponse(BaseModel):
    """Summary and detailed telemetry for a Change Impact Analysis run."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    repository_id: UUID | None
    analysis_run_id: UUID | None
    title: str
    analysis_type: str
    base_ref: str | None
    head_ref: str | None
    commit_sha: str | None
    risk_score: float
    risk_category: str
    confidence: float
    modified_files: list[str] = []
    changed_symbols: list[dict[str, Any]] = []
    affected_apis: list[dict[str, Any]] = []
    affected_services: list[str] = []
    affected_journeys: list[dict[str, Any]] = []
    missing_tests: list[dict[str, Any]] = []
    unresolved_dependencies: list[dict[str, Any]] = []
    recommended_tests: list[dict[str, Any]] = []
    risk_factors: list[dict[str, Any]] = []
    ai_summary: str | None = None
    created_at: datetime


class ChangeAnalysisDetailResponse(ChangeAnalysisResponse):
    """Full Change Impact report paired with all persisted findings."""

    findings: list[FindingResponse] = []
