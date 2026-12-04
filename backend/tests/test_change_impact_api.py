"""Integration tests for Change Impact Analysis API on commits, diffs, and findings."""

from pathlib import Path

from fastapi.testclient import TestClient
from git import Repo

from backend.tests.conftest import register_and_get_headers


def _setup_git_repo_with_two_commits(repo_dir: Path) -> str:
    pay_dir = repo_dir / "services" / "payment"
    pay_dir.mkdir(parents=True)
    pay_file = pay_dir / "main.py"
    pay_file.write_text(
        '''from fastapi import FastAPI
app = FastAPI()

@app.post("/api/payment/process")
def process_payment(order_id: str) -> dict:
    return {"paid": True, "order_id": order_id}
''',
        encoding="utf-8",
    )

    git_repo = Repo.init(repo_dir)
    with git_repo.config_writer() as cfg:
        cfg.set_value("user", "name", "DevPilot Test")
        cfg.set_value("user", "email", "test@example.com")
    git_repo.index.add(["services/payment/main.py"])
    git_repo.index.commit("Initial payment service")

    # Second commit modifying process_payment
    pay_file.write_text(
        '''from fastapi import FastAPI
app = FastAPI()

@app.post("/api/payment/process")
def process_payment(order_id: str, currency: str = "USD") -> dict:
    # Added currency parameter
    return {"paid": True, "order_id": order_id, "currency": currency}
''',
        encoding="utf-8",
    )
    git_repo.index.add(["services/payment/main.py"])
    second_commit = git_repo.index.commit("Add currency parameter to payment endpoint")
    return second_commit.hexsha


def test_change_impact_analysis_commit_and_findings_api(client: TestClient, tmp_path: Path) -> None:
    repo_dir = tmp_path / "impact-repo"
    head_sha = _setup_git_repo_with_two_commits(repo_dir)

    headers, _ = register_and_get_headers(client, email="impact@example.com")
    project = client.post("/api/v1/projects", headers=headers, json={"name": "Impact Repo"}).json()
    repo = client.post(
        "/api/v1/repositories/connect",
        headers=headers,
        json={"project_id": project["id"], "name": "impact-repo", "provider": "local", "local_path": str(repo_dir)},
    ).json()
    assert client.post(f"/api/v1/repositories/{repo['id']}/ingest", headers=headers).status_code == 200

    # Define critical ImpactTwin journey touching /api/payment/process
    client.post(
        "/api/v1/journeys",
        headers=headers,
        json={
            "project_id": project["id"],
            "name": "Customer Checkout",
            "criticality": "critical",
            "steps": [{"name": "Payment", "endpoint": "/api/payment/process", "http_method": "POST"}],
        },
    )

    # Analyze the second commit
    analysis_res = client.post(
        "/api/v1/analysis",
        headers=headers,
        json={
            "project_id": project["id"],
            "repository_id": repo["id"],
            "title": "Analyze currency parameter commit",
            "analysis_type": "commit",
            "commit_sha": head_sha,
            "include_ai_summary": True,
        },
    )
    assert analysis_res.status_code == 201, analysis_res.text
    report = analysis_res.json()
    assert "services/payment/main.py" in report["modified_files"]
    assert any(api["path"] == "/api/payment/process" for api in report["affected_apis"])
    assert any(j["name"] == "Customer Checkout" for j in report["affected_journeys"])
    assert len(report["missing_tests"]) == 1
    assert report["risk_score"] > 0
    assert report["ai_summary"] and "AI_SUGGESTED" in report["ai_summary"]

    # Findings endpoint returns evidence-backed items
    findings_res = client.get(f"/api/v1/analysis/{report['id']}/findings", headers=headers)
    assert findings_res.status_code == 200
    findings = findings_res.json()
    assert len(findings) >= 3
    assert all(f["analysis_method"] == "STATIC_INFERRED" for f in findings)

    # Dashboard reflects high-risk change if scored >= 50
    dash = client.get("/api/v1/dashboard/overview", headers=headers).json()
    if report["risk_category"] in {"high", "critical"}:
        assert dash["high_risk_changes"] == 1
