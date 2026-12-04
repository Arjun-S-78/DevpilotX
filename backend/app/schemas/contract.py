"""Pydantic schemas for OpenAPI contract ingestion, comparison, and isolated test execution."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ContractIngestRequest(BaseModel):
    """Ingest an OpenAPI YAML/JSON contract specification for a project."""

    project_id: UUID
    name: str = Field(min_length=2, max_length=200)
    service_name: str | None = Field(default=None, max_length=150)
    spec_text: str = Field(min_length=10)


class ContractCompareRequest(BaseModel):
    """Compare two OpenAPI specifications to detect breaking changes and consumer impacts."""

    project_id: UUID
    name: str = Field(default="Contract Comparison", min_length=2, max_length=200)
    service_name: str | None = Field(default=None, max_length=150)
    base_spec_text: str = Field(min_length=10)
    target_spec_text: str = Field(min_length=10)


class ContractRunTestRequest(BaseModel):
    """Run isolated contract verification checks for a stored ContractTest record."""

    contract_id: UUID
    timeout_seconds: int = Field(default=10, ge=1, le=30)


class ContractTestResponse(BaseModel):
    """Serialized OpenAPI contract record, comparison findings, and test results."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    name: str
    service_name: str | None
    spec_format: str
    base_version: str | None
    target_version: str | None
    status: str
    is_breaking: bool
    breaking_changes: list[dict[str, Any]] | None = None
    compatibility_warnings: list[dict[str, Any]] | None = None
    affected_consumers: list[dict[str, Any]] | None = None
    recommended_tests: list[dict[str, Any]] | None = None
    execution_results: list[dict[str, Any]] | None = None
    evidence_method: str
    last_executed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
