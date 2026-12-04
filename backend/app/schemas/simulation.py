"""Pydantic schemas for approval-gated isolated Failure Simulator scenarios."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SimulationCreateRequest(BaseModel):
    """Create a controlled failure simulation plan (requires approval before execution)."""

    project_id: UUID
    name: str = Field(min_length=2, max_length=200)
    scenario_type: Literal[
        "service_unavailable",
        "network_latency",
        "request_timeout",
        "database_unavailable",
        "dependency_failure",
    ]
    target_service: str = Field(min_length=1, max_length=150)
    target_environment: str = Field(default="isolated_sandbox", max_length=64)
    compose_file_path: str | None = Field(default=None, max_length=500)
    latency_ms: int | None = Field(default=None, ge=50, le=30000)
    timeout_seconds: int = Field(default=15, ge=1, le=60)
    memory_limit_mb: int = Field(default=256, ge=64, le=1024)
    cpu_limit: float = Field(default=0.5, ge=0.1, le=2.0)

    @field_validator("target_environment")
    @classmethod
    def forbid_non_sandbox_targets(cls, value: str) -> str:
        """Strictly block production or external targets."""
        cleaned = value.strip().lower()
        if cleaned != "isolated_sandbox":
            raise ValueError(
                "Failure simulations may only run against 'isolated_sandbox'. Production targets are strictly blocked."
            )
        return cleaned


class SimulationExecuteRequest(BaseModel):
    """Explicit human approval decision required before executing a simulation."""

    decision: Literal["approve", "reject"] = "approve"
    approved: bool = False


class SimulationRunResponse(BaseModel):
    """Serialized simulation run separating static predictions from observed runtime results."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    name: str
    scenario_type: str
    target_service: str
    target_environment: str
    compose_file_path: str | None
    latency_ms: int | None
    timeout_seconds: int
    memory_limit_mb: int
    cpu_limit: float
    approval_status: str
    approved_by_id: UUID | None
    approved_at: datetime | None
    status: str
    execution_mode: str
    static_predictions: dict[str, Any] | None = None
    assumptions: list[str] | None = None
    observed_results: dict[str, Any] | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime
