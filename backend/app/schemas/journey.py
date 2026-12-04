"""Pydantic schemas for ImpactTwin business journeys, validation, and human approval."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class JourneyStepPayload(BaseModel):
    """Input step when defining a journey via UI."""

    name: str = Field(min_length=1, max_length=180)
    endpoint: str = Field(min_length=1, max_length=500)
    http_method: str | None = Field(default=None, max_length=16)
    service: str | None = Field(default=None, max_length=150)


class JourneyCreateRequest(BaseModel):
    """Create a business journey from structured UI steps or a YAML definition."""

    project_id: UUID
    name: str | None = Field(default=None, min_length=2, max_length=180)
    description: str | None = Field(default=None, max_length=2000)
    criticality: Literal["low", "medium", "high", "critical"] = "medium"
    yaml_content: str | None = None
    steps: list[JourneyStepPayload] | None = None

    @model_validator(mode="after")
    def validate_definition(self):
        """Require either yaml_content or UI name + steps."""
        if self.yaml_content and self.yaml_content.strip():
            return self
        if not self.name or not self.steps or len(self.steps) == 0:
            raise ValueError("Provide either yaml_content or both name and at least one step.")
        return self


class JourneyApprovalRequest(BaseModel):
    """Human review decision for an AI-suggested journey."""

    decision: Literal["approve", "reject"]


class JourneySuggestRequest(BaseModel):
    """Request AI-assisted journey suggestions for a project."""

    project_id: UUID
    focus_hint: str | None = Field(default=None, max_length=300)


class JourneyStepResponse(BaseModel):
    """Serialized ImpactTwin journey step with evidence metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    journey_id: UUID
    project_id: UUID
    step_order: int
    name: str
    expected_endpoint: str
    expected_http_method: str | None
    expected_service: str | None
    mapping_status: str
    endpoint_id: UUID | None
    symbol_id: UUID | None
    service_key: str | None
    file_path: str | None
    line_number: int | None
    evidence_method: str
    confidence: float
    evidence_details: dict[str, Any] | None = None


class JourneyResponse(BaseModel):
    """Serialized ImpactTwin business journey."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    name: str
    description: str | None
    criticality: str
    definition_source: str
    yaml_content: str | None
    status: str
    is_ai_suggested: bool
    approval_status: str
    approved_by_id: UUID | None
    approved_at: datetime | None
    evidence_method: str
    last_validated_at: datetime | None
    created_at: datetime
    updated_at: datetime
    steps: list[JourneyStepResponse] = []


class JourneyValidationSummaryResponse(BaseModel):
    """Response returned by POST /api/v1/journeys/{journey_id}/validate."""

    journey: JourneyResponse
    mapped_count: int
    unmapped_count: int
    broken_count: int
    unverified_count: int
