"""Tests for projects, RBAC, org isolation, repository connection, and dashboard."""

from pathlib import Path
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.models.user import User
from backend.tests.conftest import register_and_get_headers


def test_project_crud_and_dashboard_overview(client: TestClient, tmp_path: Path) -> None:
    headers, _ = register_and_get_headers(client, email="owner@example.com")

    # Empty dashboard starts at zero
    empty_dash = client.get("/api/v1/dashboard/overview", headers=headers)
    assert empty_dash.status_code == 200
    assert empty_dash.json()["total_projects"] == 0
    assert empty_dash.json()["repositories_connected"] == 0

    # Create project
    create_res = client.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "name": "E-Commerce Checkout",
            "description": "Six-service checkout platform",
            "criticality": "critical",
            "default_branch": "main",
        },
    )
    assert create_res.status_code == 201
    project = create_res.json()
    project_id = project["id"]
    assert project["slug"] == "e-commerce-checkout"
    assert project["criticality"] == "critical"

    # Connect GitHub repository with embedded token -> secret must be redacted
    repo_res = client.post(
        "/api/v1/repositories/connect",
        headers=headers,
        json={
            "project_id": project_id,
            "name": "checkout-core",
            "provider": "github",
            "repo_url": "https://user:ghp_secret123456@github.com/example/checkout.git",
            "default_branch": "main",
        },
    )
    assert repo_res.status_code == 201
    repo_data = repo_res.json()
    assert repo_data["access_mode"] == "read_only"
    assert "ghp_secret123456" not in (repo_data["repo_url"] or "")
    assert "***:***" in (repo_data["repo_url"] or "")

    # Connect local repository directory
    local_repo_res = client.post(
        "/api/v1/repositories/connect",
        headers=headers,
        json={
            "project_id": project_id,
            "name": "local-sample",
            "provider": "local",
            "local_path": str(tmp_path),
            "default_branch": "main",
        },
    )
    assert local_repo_res.status_code == 201
    assert local_repo_res.json()["connection_status"] == "connected"

    # Non-existent local directory fails with 400
    bad_local = client.post(
        "/api/v1/repositories/connect",
        headers=headers,
        json={
            "project_id": project_id,
            "name": "missing-dir",
            "provider": "local",
            "local_path": str(tmp_path / "does-not-exist"),
        },
    )
    assert bad_local.status_code == 400

    # Dashboard reflects real counts and breakdowns
    dash_res = client.get("/api/v1/dashboard/overview", headers=headers)
    assert dash_res.status_code == 200
    assert dash_res.json()["total_projects"] == 1
    assert dash_res.json()["repositories_connected"] == 2
    assert "risk_distribution" in dash_res.json()
    assert "journey_status_counts" in dash_res.json()

    # Update & read detail
    patch_res = client.patch(
        f"/api/v1/projects/{project_id}",
        headers=headers,
        json={"criticality": "high", "description": "Updated description"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["criticality"] == "high"

    detail_res = client.get(f"/api/v1/projects/{project_id}", headers=headers)
    assert detail_res.status_code == 200
    assert len(detail_res.json()["repositories"]) == 2

    # Disconnect a single repository cleanly
    del_repo_res = client.delete(f"/api/v1/repositories/{repo_data['id']}", headers=headers)
    assert del_repo_res.status_code == 204
    after_repo_del = client.get(f"/api/v1/projects/{project_id}", headers=headers).json()
    assert len(after_repo_del["repositories"]) == 1

    # Delete project
    del_res = client.delete(f"/api/v1/projects/{project_id}", headers=headers)
    assert del_res.status_code == 204
    assert client.get(f"/api/v1/projects/{project_id}", headers=headers).status_code == 404


def test_organization_isolation_and_viewer_rbac(client: TestClient, db_session: Session) -> None:
    headers_a, _ = register_and_get_headers(client, email="org_a@example.com", organization_name="Org A")
    headers_b, payload_b = register_and_get_headers(client, email="org_b@example.com", organization_name="Org B")

    proj_a = client.post(
        "/api/v1/projects",
        headers=headers_a,
        json={"name": "Org A Private Project"},
    ).json()

    # Org B cannot view or modify Org A's project
    assert client.get(f"/api/v1/projects/{proj_a['id']}", headers=headers_b).status_code == 404
    assert client.patch(f"/api/v1/projects/{proj_a['id']}", headers=headers_b, json={"name": "Hack"}).status_code == 404

    # Downgrade Org B user to viewer and confirm write endpoint returns 403
    user_b = db_session.get(User, UUID(payload_b["user"]["id"]))
    assert user_b is not None
    user_b.role = "viewer"
    db_session.commit()

    forbidden = client.post(
        "/api/v1/projects",
        headers=headers_b,
        json={"name": "Viewer Should Fail"},
    )
    assert forbidden.status_code == 403
