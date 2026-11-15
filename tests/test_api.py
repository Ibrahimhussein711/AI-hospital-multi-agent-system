from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_workflow
from app.config import get_settings


@pytest.fixture
def client(settings):
    get_workflow.cache_clear()
    from app.main import create_app

    app = create_app()
    c = TestClient(app)
    yield c
    get_workflow.cache_clear()


def test_health_endpoint(client):
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["demo_mode"] is True


def test_submit_case_returns_final_summary(client):
    payload = {
        "patient": {
            "age": 45,
            "sex": "male",
            "symptoms": ["chest pain", "shortness of breath"],
            "duration": "2 hours",
            "medical_history": ["hypertension"],
            "vital_signs": {"heart_rate": 110, "blood_pressure": "150/95", "oxygen_saturation": 94},
        }
    }
    resp = client.post("/api/v1/cases", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["final_response"] is not None
    assert body["final_response"]["status"] == "success"
    assert body["triage_result"]["data"]["urgency"] in ("emergency", "urgent", "non_urgent")


def test_submit_case_rejects_invalid_payload(client):
    resp = client.post("/api/v1/cases", json={"patient": {"age": -5}})
    assert resp.status_code == 422


def test_api_key_enforced_when_configured(monkeypatch, settings):
    monkeypatch.setenv("API_KEY", "secret123")
    get_settings.cache_clear()
    get_workflow.cache_clear()
    from app.main import create_app

    app = create_app()
    c = TestClient(app)
    resp = c.get("/api/v1/health")
    assert resp.status_code == 401

    resp_ok = c.get("/api/v1/health", headers={"X-API-Key": "secret123"})
    assert resp_ok.status_code == 200
    get_settings.cache_clear()
