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


def test_api_key_protects_routes_but_not_health(monkeypatch, settings):
    monkeypatch.setenv("API_KEY", "secret123")
    get_settings.cache_clear()
    get_workflow.cache_clear()
    from app.main import create_app

    app = create_app()
    c = TestClient(app)

    # Health stays public for container probes and the dashboard status poll.
    assert c.get("/api/v1/health").status_code == 200

    # Every other API route requires the key.
    assert c.get("/api/v1/knowledge-base/documents").status_code == 401
    resp_ok = c.get(
        "/api/v1/knowledge-base/documents",
        headers={"X-API-Key": "secret123"},
    )
    assert resp_ok.status_code == 200
    get_settings.cache_clear()


def test_health_reports_active_models(client):
    body = client.get("/api/v1/health").json()
    # Tests run without a Groq key, so the active clients are the demo ones
    # even if a backend name is configured.
    assert body["active_agent_model"] == "medgemma-demo-heuristic"
    assert body["active_synthesis_model"] == "qwen-demo-template"


def test_knowledge_base_upload_rejects_oversized_file(client):
    from app.api.routes import MAX_KB_UPLOAD_BYTES

    big = b"a" * (MAX_KB_UPLOAD_BYTES + 1)
    resp = client.post(
        "/api/v1/knowledge-base/documents/upload",
        files={"file": ("too_big.md", big, "text/markdown")},
    )
    assert resp.status_code == 413


def test_demo_summary_does_not_claim_radiology_without_image(client):
    payload = {"patient": {"age": 40, "symptoms": ["chest pain"], "has_imaging": False}}
    body = client.post("/api/v1/cases", json=payload).json()
    findings = body["clinical_reasoning"]["data"]["key_findings"]
    assert not any("Radiology findings incorporated" in f for f in findings)
