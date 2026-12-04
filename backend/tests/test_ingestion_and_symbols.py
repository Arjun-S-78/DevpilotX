"""Integration tests for repository ingestion, code explorer symbols, and endpoints API."""

from pathlib import Path

from fastapi.testclient import TestClient
from git import Repo

from backend.tests.conftest import register_and_get_headers


def _create_sample_git_repo(repo_dir: Path) -> str:
    app_dir = repo_dir / "app" / "services"
    tests_dir = repo_dir / "tests"
    app_dir.mkdir(parents=True)
    tests_dir.mkdir(parents=True)

    (app_dir / "payment.py").write_text(
        '''from fastapi import APIRouter
import requests
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api/payment")


@router.post("/process")
def process_payment(order_id: str, db: Session) -> dict:
    """Charge payment gateway and notify order service."""
    db.commit()
    requests.post("http://order-service/api/orders/create", json={"order_id": order_id})
    return {"ok": True}
''',
        encoding="utf-8",
    )
    (tests_dir / "test_payment.py").write_text(
        "def test_placeholder():\n    assert True\n",
        encoding="utf-8",
    )
    (repo_dir / "journey.yaml").write_text("journey:\n  name: Checkout\n", encoding="utf-8")

    git_repo = Repo.init(repo_dir)
    git_repo.index.add(["app/services/payment.py", "tests/test_payment.py", "journey.yaml"])
    with git_repo.config_writer() as cfg:
        cfg.set_value("user", "name", "DevPilot Test")
        cfg.set_value("user", "email", "test@example.com")
    commit = git_repo.index.commit("Initial sample commit")
    return commit.hexsha


def test_ingest_local_git_repo_and_query_explorer(client: TestClient, tmp_path: Path) -> None:
    sample_dir = tmp_path / "sample-repo"
    expected_sha = _create_sample_git_repo(sample_dir)

    headers, _ = register_and_get_headers(client, email="ingest@example.com")
    other_headers, _ = register_and_get_headers(client, email="other@example.com", organization_name="Other Org")

    project = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": "Sample Checkout"},
    ).json()

    repo = client.post(
        "/api/v1/repositories/connect",
        headers=headers,
        json={
            "project_id": project["id"],
            "name": "sample-checkout",
            "provider": "local",
            "local_path": str(sample_dir),
            "default_branch": "master",
        },
    ).json()

    # Cross-org ingestion attempt blocked
    assert client.post(f"/api/v1/repositories/{repo['id']}/ingest", headers=other_headers).status_code == 404

    # Ingest repository
    ingest_res = client.post(f"/api/v1/repositories/{repo['id']}/ingest", headers=headers)
    assert ingest_res.status_code == 200, ingest_res.text
    ingest_data = ingest_res.json()
    assert ingest_data["status"] == "completed"
    assert ingest_data["commit_sha"] == expected_sha
    assert ingest_data["files_scanned"] == 3
    assert ingest_data["total_endpoints"] == 1
    assert ingest_data["total_symbols"] >= 5

    # Files endpoint
    files_res = client.get(f"/api/v1/repositories/{repo['id']}/files", headers=headers)
    assert files_res.status_code == 200
    files = files_res.json()
    assert {f["file_path"] for f in files} == {
        "app/services/payment.py",
        "tests/test_payment.py",
        "journey.yaml",
    }
    payment_file = next(f for f in files if f["file_path"] == "app/services/payment.py")
    file_detail = client.get(f"/api/v1/repositories/{repo['id']}/files/{payment_file['id']}", headers=headers)
    assert file_detail.status_code == 200
    assert "process_payment" in file_detail.json()["content_text"]

    # Endpoints endpoint
    ep_res = client.get(f"/api/v1/repositories/{repo['id']}/endpoints", headers=headers)
    assert ep_res.status_code == 200
    endpoints = ep_res.json()
    assert len(endpoints) == 1
    assert endpoints[0]["http_method"] == "POST"
    assert endpoints[0]["path"] == "/api/payment/process"
    assert endpoints[0]["handler_name"] == "process_payment"

    # Search symbols & inspect snippet
    sym_res = client.get(
        "/api/v1/symbols",
        headers=headers,
        params={"repository_id": repo["id"], "q": "process_payment"},
    )
    assert sym_res.status_code == 200
    symbols = sym_res.json()
    assert len(symbols) >= 1
    target_symbol = next(s for s in symbols if s["symbol_type"] == "function")
    assert target_symbol["file_path"] == "app/services/payment.py"
    assert target_symbol["analysis_method"] == "STATIC_INFERRED"

    detail_res = client.get(f"/api/v1/symbols/{target_symbol['id']}", headers=headers)
    assert detail_res.status_code == 200
    snippet = detail_res.json()["snippet"]
    assert any(line["is_target"] and "def process_payment" in line["text"] for line in snippet)

    # Cross-org symbol inspection blocked
    assert client.get(f"/api/v1/symbols/{target_symbol['id']}", headers=other_headers).status_code == 404

    # Dashboard reflects analyzed repo and discovered architecture components
    dash = client.get("/api/v1/dashboard/overview", headers=headers).json()
    assert dash["repositories_analyzed"] == 1
    assert dash["architecture_components"] >= 3
