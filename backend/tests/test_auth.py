"""Tests for user registration, login, JWT validation, and audit logs."""

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.audit_log import AuditLog


def test_register_login_and_me_flow(client: TestClient, db_session: Session) -> None:
    reg_res = client.post(
        "/api/v1/auth/register",
        json={
            "email": "student@example.edu",
            "full_name": "CS Student",
            "password": "SecurePassword123",
            "organization_name": "Portfolio Lab",
        },
    )
    assert reg_res.status_code == 201
    reg_data = reg_res.json()
    assert reg_data["token_type"] == "bearer"
    assert reg_data["user"]["email"] == "student@example.edu"
    assert reg_data["user"]["organization_name"] == "Portfolio Lab"
    assert "hashed_password" not in reg_data["user"]

    # Duplicate email fails with 409
    dup_res = client.post(
        "/api/v1/auth/register",
        json={
            "email": "student@example.edu",
            "full_name": "Duplicate",
            "password": "SecurePassword123",
        },
    )
    assert dup_res.status_code == 409

    # Login succeeds
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "student@example.edu", "password": "SecurePassword123"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]

    # /auth/me returns profile
    me_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "student@example.edu"

    # Audit log entries recorded
    logs = db_session.scalars(select(AuditLog)).all()
    actions = {log.action for log in logs}
    assert {"auth.register", "auth.login"}.issubset(actions)


def test_login_invalid_credentials_and_unauthenticated_me(client: TestClient) -> None:
    unauth_res = client.get("/api/v1/auth/me")
    assert unauth_res.status_code == 401

    bad_token_res = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"})
    assert bad_token_res.status_code == 401

    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "WrongPassword123"},
    )
    assert bad_login.status_code == 401
