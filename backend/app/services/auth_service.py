"""Authentication and user onboarding service."""

import re
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.security import create_access_token, hash_password, verify_password
from backend.app.models.organization import Organization
from backend.app.models.user import User
from backend.app.schemas.auth import TokenResponse, UserLoginRequest, UserRegisterRequest, UserResponse
from backend.app.services.audit_service import record_audit_log


def _slugify(value: str) -> str:
    """Convert a display name into a URL-safe lowercase slug."""
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return cleaned or "workspace"


def _unique_org_slug(db: Session, base_name: str) -> str:
    """Generate a unique organization slug."""
    base_slug = _slugify(base_name)
    existing = db.scalar(select(Organization).where(Organization.slug == base_slug))
    if existing is None:
        return base_slug
    return f"{base_slug}-{uuid4().hex[:6]}"


def build_user_response(user: User, organization_name: str | None = None) -> UserResponse:
    """Build a public UserResponse without exposing password hashes."""
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        organization_id=user.organization_id,
        organization_name=organization_name or (user.organization.name if user.organization else None),
        created_at=user.created_at,
    )


def register_user(db: Session, payload: UserRegisterRequest) -> TokenResponse:
    """Register a new user, create their workspace organization, and return a JWT."""
    normalized_email = payload.email.strip().lower()
    existing_user = db.scalar(select(User).where(User.email == normalized_email))
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    org_name = payload.organization_name.strip() if payload.organization_name else f"{payload.full_name.strip()}'s Workspace"
    organization = Organization(
        name=org_name,
        slug=_unique_org_slug(db, org_name),
        description="DevPilot X workspace",
    )
    db.add(organization)
    db.flush()

    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role="admin",
        is_active=True,
        organization_id=organization.id,
    )
    db.add(user)
    db.flush()

    record_audit_log(
        db,
        action="auth.register",
        resource_type="user",
        resource_id=user.id,
        user_id=user.id,
        organization_id=organization.id,
        details={"email": normalized_email, "organization_slug": organization.slug},
    )
    db.commit()
    db.refresh(user)
    db.refresh(organization)

    token = create_access_token(user.id, user.email, user.role)
    return TokenResponse(
        access_token=token,
        user=build_user_response(user, organization_name=organization.name),
    )


def login_user(db: Session, payload: UserLoginRequest) -> TokenResponse:
    """Authenticate an existing user with email and password."""
    normalized_email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This user account is inactive.",
        )

    record_audit_log(
        db,
        action="auth.login",
        resource_type="user",
        resource_id=user.id,
        user_id=user.id,
        organization_id=user.organization_id,
        details={"email": normalized_email},
    )
    db.commit()

    token = create_access_token(user.id, user.email, user.role)
    return TokenResponse(
        access_token=token,
        user=build_user_response(user),
    )
