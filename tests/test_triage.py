from __future__ import annotations

from app.agents.triage.agent import TriageAgent
from app.models.medgemma import DemoMedGemmaClient
from app.schemas.common import AgentStatus


def make_agent() -> TriageAgent:
    return TriageAgent(DemoMedGemmaClient())


def test_normal_case():
    agent = make_agent()
    result = agent.run({"patient_data": {"age": 30, "symptoms": ["mild headache"], "vital_signs": None}})
    assert result.status == AgentStatus.SUCCESS
    assert result.data["urgency"] in ("non_urgent", "urgent", "emergency")


def test_red_flag_case_is_emergency():
    agent = make_agent()
    result = agent.run({
        "patient_data": {
            "age": 58, "symptoms": ["severe chest pain", "shortness of breath"],
            "vital_signs": {"heart_rate": 132, "oxygen_saturation": 89},
        }
    })
    assert result.status == AgentStatus.SUCCESS
    assert result.data["urgency"] == "emergency"
    assert len(result.data["red_flags"]) > 0


def test_demo_triage_reports_supplied_symptoms():
    agent = make_agent()
    result = agent.run({
        "patient_data": {
            "age": 58,
            "symptoms": ["chest pain", "shortness of breath"],
            "vital_signs": {"heart_rate": 88, "oxygen_saturation": 97},
        }
    })
    assert result.status == AgentStatus.SUCCESS
    assert result.data["symptoms"] == ["chest pain", "shortness of breath"]
    assert "2 reported symptom(s)" in result.data["reasoning"]


def test_missing_information_is_reported():
    agent = make_agent()
    result = agent.run({"patient_data": {"symptoms": ["cough"], "age": None, "duration": None, "vital_signs": None}})
    assert result.status == AgentStatus.SUCCESS
    assert isinstance(result.data["missing_information"], list)


def test_empty_input_is_error():
    agent = make_agent()
    result = agent.run({"patient_data": {"symptoms": [], "free_text_notes": None}})
    assert result.status == AgentStatus.ERROR
    assert result.errors[0].code == "EMPTY_INPUT"


def test_invalid_input_missing_patient_data():
    agent = make_agent()
    result = agent.run({})
    assert result.status == AgentStatus.ERROR


def test_malformed_model_response_is_handled(monkeypatch):
    agent = make_agent()

    def broken_generate(prompt, **kwargs):
        return "not json at all"

    monkeypatch.setattr(agent._client, "generate", broken_generate)
    result = agent.run({"patient_data": {"symptoms": ["fever"], "vital_signs": None}})
    assert result.status == AgentStatus.ERROR
    assert result.errors[0].code == "MALFORMED_MODEL_OUTPUT"


def test_model_failure_is_retried_then_reported(monkeypatch):
    agent = make_agent()
    agent.max_retries = 1
    agent.retry_backoff_seconds = 0.01
    calls = {"n": 0}

    def always_fail(prompt, **kwargs):
        calls["n"] += 1
        raise __import__("app.models.medgemma", fromlist=["MedGemmaUnavailableError"]).MedGemmaUnavailableError("down")

    monkeypatch.setattr(agent._client, "generate", always_fail)
    result = agent.run({"patient_data": {"symptoms": ["fever"], "vital_signs": None}})
    assert result.status == AgentStatus.ERROR
    assert result.errors[0].code == "MODEL_UNAVAILABLE"
    assert calls["n"] == 2  # initial attempt + 1 retry
