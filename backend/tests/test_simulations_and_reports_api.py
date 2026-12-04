"""Integration tests for Failure Simulator safety gates and downloadable 10-section Reports."""

from pathlib import Path

from fastapi.testclient import TestClient

from backend.tests.conftest import register_and_get_headers


def test_simulation_approval_guardrails_and_downloadable_reports(client: TestClient, tmp_path: Path) -> None:
    repo_dir = tmp_path / "sim-repo"
    pay_dir = repo_dir / "services" / "payment"
    pay_dir.mkdir(parents=True)
    (pay_dir / "main.py").write_text(
        '''from fastapi import FastAPI
app = FastAPI()

@app.post("/api/payment/process")
def process_payment():
    return {"paid": True}
''',
        encoding="utf-8",
    )

    headers, _ = register_and_get_headers(client, email="sim@example.com")
    project = client.post("/api/v1/projects", headers=headers, json={"name": "Reliability Lab"}).json()
    repo = client.post(
        "/api/v1/repositories/connect",
        headers=headers,
        json={"project_id": project["id"], "name": "sim-repo", "provider": "local", "local_path": str(repo_dir)},
    ).json()
    assert client.post(f"/api/v1/repositories/{repo['id']}/ingest", headers=headers).status_code == 200

    # Production target must be strictly rejected
    prod_blocked = client.post(
        "/api/v1/simulations",
        headers=headers,
        json={
            "project_id": project["id"],
            "name": "Unsafe Prod Simulation",
            "scenario_type": "service_unavailable",
            "target_service": "payment",
            "target_environment": "production",
        },
    )
    assert prod_blocked.status_code == 422

    # Plan valid isolated sandbox simulation
    plan_res = client.post(
        "/api/v1/simulations",
        headers=headers,
        json={
            "project_id": project["id"],
            "name": "Payment Outage Drill",
            "scenario_type": "service_unavailable",
            "target_service": "payment",
            "target_environment": "isolated_sandbox",
            "timeout_seconds": 10,
            "memory_limit_mb": 256,
        },
    )
    assert plan_res.status_code == 201, plan_res.text
    sim = plan_res.json()
    assert sim["status"] == "awaiting_approval"
    assert sim["approval_status"] == "pending_approval"
    assert sim["static_predictions"]["evidence_method"] == "STATIC_INFERRED"
    assert sim["observed_results"]["executed"] is False

    # Cannot execute without explicit approval=True
    unapproved = client.post(
        f"/api/v1/simulations/{sim['id']}/execute",
        headers=headers,
        json={"decision": "approve", "approved": False},
    )
    assert unapproved.status_code == 400

    # Explicit approval executes safely (honestly marks skipped_no_docker when Docker isn't installed)
    executed = client.post(
        f"/api/v1/simulations/{sim['id']}/execute",
        headers=headers,
        json={"decision": "approve", "approved": True},
    )
    assert executed.status_code == 200
    assert executed.json()["approval_status"] == "approved"
    assert executed.json()["status"] in {"completed", "skipped_no_docker"}

    # Generate and download 10-section report
    analysis = client.post(
        "/api/v1/analysis",
        headers=headers,
        json={
            "project_id": project["id"],
            "title": "Payment Change Check",
            "analysis_type": "diff",
            "diff_text": "diff --git a/services/payment/main.py b/services/payment/main.py\n+++ b/services/payment/main.py\n@@ -4,2 +4,3 @@\n+@app.post('/api/payment/process')\n",
        },
    ).json()

    reports_list = client.get("/api/v1/reports", headers=headers)
    assert reports_list.status_code == 200
    assert len(reports_list.json()) >= 2

    report_res = client.get(f"/api/v1/reports/{analysis['id']}", headers=headers)
    assert report_res.status_code == 200
    report_json = report_res.json()
    for required_key in (
        "project_overview",
        "architecture_summary",
        "changed_components",
        "affected_services",
        "affected_apis",
        "affected_business_journeys",
        "risk_assessment",
        "evidence",
        "recommended_tests",
        "unresolved_dependencies",
    ):
        assert required_key in report_json

    md_download = client.get(f"/api/v1/reports/{analysis['id']}/download?format=markdown", headers=headers)
    assert md_download.status_code == 200
    assert "# DevPilot X Intelligence Report" in md_download.text
    assert "## 10. Unresolved Dependencies" in md_download.text

    json_download = client.get(f"/api/v1/reports/{analysis['id']}/download?format=json", headers=headers)
    assert json_download.status_code == 200
    assert "application/json" in json_download.headers["content-type"]
