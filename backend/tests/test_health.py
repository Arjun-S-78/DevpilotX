"""Tests for core root, health, and system info endpoints."""

from fastapi.testclient import TestClient


def test_root_and_health_and_system_info(client: TestClient) -> None:
    root_res = client.get("/")
    assert root_res.status_code == 200
    assert root_res.json()["status"] == "running"

    health_res = client.get("/health")
    assert health_res.status_code == 200
    assert health_res.json()["status"] == "healthy"
    assert "timestamp" in health_res.json()

    info_res = client.get("/api/v1/system/info")
    assert info_res.status_code == 200
    assert info_res.json()["application"] == "DevPilot X"
