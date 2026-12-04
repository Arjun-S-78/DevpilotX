"""Audit logging service for security-sensitive and state-changing actions."""

from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from backend.app.core.security import redact_secrets
from backend.app.models.audit_log import AuditLog


def _sanitize_details(details: dict[str, Any] | None) -> dict[str, Any] | None:
    """Recursively redact secrets from string values inside audit log details."""
    if details is None:
        return None
    cleaned: dict[str, Any] = {}
    for key, value in details.items():
        if any(secret_key in key.lower() for secret_key in ("password", "token", "secret", "api_key")):
            cleaned[key] = "***REDACTED***"
        elif isinstance(value, str):
            cleaned[key] = redact_secrets(value)
        elif isinstance(value, dict):
            cleaned[key] = _sanitize_details(value)
        else:
            cleaned[key] = value
    return cleaned


def record_audit_log(
    db: Session,
    *,
    action: str,
    resource_type: str,
    resource_id: str | UUID | None = None,
    user_id: UUID | None = None,
    organization_id: UUID | None = None,
    project_id: UUID | None = None,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    """Persist an immutable audit log entry inside the active transaction."""
    entry = AuditLog(
        user_id=user_id,
        organization_id=organization_id,
        project_id=project_id,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        details=_sanitize_details(details),
    )
    db.add(entry)
    return entry
