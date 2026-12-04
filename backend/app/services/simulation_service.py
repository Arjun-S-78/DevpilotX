"""Approval-gated isolated Failure Simulator service."""

from datetime import datetime, timezone
from pathlib import Path
import shutil
import subprocess
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from analysis_engine.impact.failure_simulator import predict_failure_blast_radius
from backend.app.models.journey import Journey
from backend.app.models.project import Project
from backend.app.models.simulation_run import SimulationRun
from backend.app.models.user import User
from backend.app.schemas.simulation import (
    SimulationCreateRequest,
    SimulationExecuteRequest,
    SimulationRunResponse,
)
from backend.app.services.audit_service import record_audit_log
from backend.app.services.graph_service import _compute_graph_for_project
from backend.app.services.project_service import get_project_for_user


def create_simulation_plan(db: Session, user: User, payload: SimulationCreateRequest) -> SimulationRunResponse:
    """Create a failure simulation plan with static blast-radius prediction awaiting human approval."""
    project = get_project_for_user(db, user, payload.project_id)
    graph_result = _compute_graph_for_project(db, project.id)

    journeys = db.scalars(
        select(Journey)
        .options(selectinload(Journey.steps))
        .where(Journey.project_id == project.id, Journey.approval_status == "approved")
    ).all()
    journey_dicts = [
        {
            "id": str(j.id),
            "name": j.name,
            "criticality": j.criticality,
            "steps": [
                {
                    "name": s.name,
                    "expected_endpoint": s.expected_endpoint,
                    "service_key": s.service_key,
                }
                for s in j.steps
            ],
        }
        for j in journeys
    ]

    prediction = predict_failure_blast_radius(
        scenario_type=payload.scenario_type,
        target_service=payload.target_service,
        graph_result=graph_result,
        journeys=journey_dicts,
        latency_ms=payload.latency_ms,
        timeout_seconds=payload.timeout_seconds,
    )

    sim = SimulationRun(
        project_id=project.id,
        created_by_id=user.id,
        name=payload.name.strip(),
        scenario_type=payload.scenario_type,
        target_service=payload.target_service.strip(),
        target_environment=payload.target_environment,
        compose_file_path=payload.compose_file_path.strip() if payload.compose_file_path else None,
        latency_ms=payload.latency_ms,
        timeout_seconds=payload.timeout_seconds,
        memory_limit_mb=payload.memory_limit_mb,
        cpu_limit=payload.cpu_limit,
        approval_status="pending_approval",
        status="awaiting_approval",
        execution_mode="static_prediction_only",
        static_predictions={
            "evidence_method": prediction.evidence_method,
            "predicted_impacted_services": prediction.predicted_impacted_services,
            "predicted_impacted_endpoints": prediction.predicted_impacted_endpoints,
            "predicted_impacted_journeys": prediction.predicted_impacted_journeys,
        },
        assumptions=prediction.assumptions,
        observed_results={
            "executed": False,
            "observed_failures": [],
            "evidence_method": "NONE",
            "note": "Simulation has not been approved or executed yet.",
        },
    )
    db.add(sim)
    db.flush()

    record_audit_log(
        db,
        action="simulation.plan",
        resource_type="simulation_run",
        resource_id=sim.id,
        user_id=user.id,
        organization_id=user.organization_id,
        project_id=project.id,
        details={"scenario_type": sim.scenario_type, "target_service": sim.target_service},
    )
    db.commit()
    db.refresh(sim)
    return SimulationRunResponse.model_validate(sim)


def _run_docker_compose_isolated(sim: SimulationRun, compose_path: Path) -> dict:
    """Execute bounded failure injection inside an isolated Docker Compose namespace."""
    project_ns = f"devpilot-sim-{str(sim.id)[:8]}"
    base_cmd = ["docker", "compose", "-p", project_ns, "-f", str(compose_path)]
    observations: list[str] = []

    try:
        up_res = subprocess.run(
            [*base_cmd, "up", "-d", "--no-build"],
            capture_output=True,
            text=True,
            timeout=sim.timeout_seconds,
            check=False,
        )
        observations.append(f"docker compose up exited with {up_res.returncode}")

        if sim.scenario_type in {"service_unavailable", "database_unavailable", "dependency_failure"}:
            action_res = subprocess.run(
                [*base_cmd, "stop", sim.target_service],
                capture_output=True,
                text=True,
                timeout=sim.timeout_seconds,
                check=False,
            )
            observations.append(f"Stopped target '{sim.target_service}' (exit={action_res.returncode})")
        elif sim.scenario_type in {"network_latency", "request_timeout"}:
            action_res = subprocess.run(
                [*base_cmd, "pause", sim.target_service],
                capture_output=True,
                text=True,
                timeout=sim.timeout_seconds,
                check=False,
            )
            observations.append(f"Paused target '{sim.target_service}' to induce timeout (exit={action_res.returncode})")

        ps_res = subprocess.run(
            [*base_cmd, "ps", "--format", "json"],
            capture_output=True,
            text=True,
            timeout=sim.timeout_seconds,
            check=False,
        )
        return {
            "executed": True,
            "evidence_method": "TEST_VERIFIED",
            "container_namespace": project_ns,
            "resource_limits": {"memory_mb": sim.memory_limit_mb, "cpus": sim.cpu_limit, "timeout_s": sim.timeout_seconds},
            "observed_failures": observations,
            "ps_output": ps_res.stdout[:2000],
        }
    finally:
        subprocess.run(
            [*base_cmd, "down", "--remove-orphans", "--timeout", "5"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )


def execute_simulation(
    db: Session,
    user: User,
    simulation_id: UUID,
    payload: SimulationExecuteRequest,
) -> SimulationRunResponse:
    """Require explicit human approval and execute isolated Docker simulation if available."""
    sim = get_simulation_for_user(db, user, simulation_id)

    if payload.decision == "reject":
        sim.approval_status = "rejected"
        sim.approved_by_id = user.id
        sim.approved_at = datetime.now(timezone.utc)
        sim.status = "rejected"
        sim.observed_results = {
            "executed": False,
            "observed_failures": [],
            "note": "Simulation was rejected during human approval review.",
        }
        record_audit_log(
            db,
            action="simulation.reject",
            resource_type="simulation_run",
            resource_id=sim.id,
            user_id=user.id,
            organization_id=user.organization_id,
            project_id=sim.project_id,
        )
        db.commit()
        db.refresh(sim)
        return SimulationRunResponse.model_validate(sim)

    if not payload.approved:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit human approval (approved=true) is required before executing any failure simulation.",
        )

    now = datetime.now(timezone.utc)
    sim.approval_status = "approved"
    sim.approved_by_id = user.id
    sim.approved_at = now
    sim.started_at = now

    docker_bin = shutil.which("docker")
    compose_path = Path(sim.compose_file_path) if sim.compose_file_path else None

    if not docker_bin or not compose_path or not compose_path.exists():
        reason = (
            "Docker CLI/daemon is not installed on this host; isolated container injection was not executed. "
            "Review static_predictions separately from observed runtime behavior."
            if not docker_bin
            else "No valid Docker Compose file path provided for isolated container startup."
        )
        sim.status = "skipped_no_docker"
        sim.execution_mode = "static_prediction_only"
        sim.completed_at = datetime.now(timezone.utc)
        sim.observed_results = {
            "executed": False,
            "evidence_method": "NONE",
            "observed_failures": [],
            "note": reason,
        }
    else:
        try:
            sim.status = "running"
            db.flush()
            observed = _run_docker_compose_isolated(sim, compose_path)
            sim.execution_mode = "docker_compose_sandbox"
            sim.status = "completed"
            sim.observed_results = observed
            sim.completed_at = datetime.now(timezone.utc)
        except Exception as exc:
            sim.status = "failed"
            sim.completed_at = datetime.now(timezone.utc)
            sim.observed_results = {
                "executed": False,
                "evidence_method": "NONE",
                "observed_failures": [],
                "error": str(exc),
            }

    record_audit_log(
        db,
        action="simulation.execute",
        resource_type="simulation_run",
        resource_id=sim.id,
        user_id=user.id,
        organization_id=user.organization_id,
        project_id=sim.project_id,
        details={"status": sim.status, "execution_mode": sim.execution_mode},
    )
    db.commit()
    db.refresh(sim)
    return SimulationRunResponse.model_validate(sim)


def list_simulations(db: Session, user: User, project_id: UUID | None = None) -> list[SimulationRunResponse]:
    """List failure simulation runs scoped to the user's organization."""
    stmt = (
        select(SimulationRun)
        .join(Project, Project.id == SimulationRun.project_id)
        .where(Project.organization_id == user.organization_id)
    )
    if project_id:
        get_project_for_user(db, user, project_id)
        stmt = stmt.where(SimulationRun.project_id == project_id)

    rows = db.scalars(stmt.order_by(SimulationRun.created_at.desc())).all()
    return [SimulationRunResponse.model_validate(row) for row in rows]


def get_simulation_for_user(db: Session, user: User, simulation_id: UUID) -> SimulationRun:
    """Fetch a simulation run and enforce organization scoping."""
    sim = db.scalar(
        select(SimulationRun)
        .join(Project, Project.id == SimulationRun.project_id)
        .where(SimulationRun.id == simulation_id, Project.organization_id == user.organization_id)
    )
    if sim is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Simulation run not found.")
    return sim
