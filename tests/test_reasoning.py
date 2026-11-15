from __future__ import annotations

from app.agents.clinical_reasoning.agent import ClinicalReasoningAgent
from app.models.medgemma import DemoMedGemmaClient
from app.schemas.common import AgentStatus


def make_agent() -> ClinicalReasoningAgent:
    return ClinicalReasoningAgent(DemoMedGemmaClient())


def test_combines_all_three_sources():
    agent = make_agent()
    result = agent.run({
        "patient_data": {"age": 40, "symptoms": ["chest pain"]},
        "triage_result": {"urgency": "urgent"},
        "lab_result": {"abnormal_count": 1},
        "radiology_result": {"findings": []},
    })
    assert result.status == AgentStatus.SUCCESS
    assert len(result.data["key_findings"]) >= 1


def test_partial_when_one_source_missing():
    agent = make_agent()
    result = agent.run({
        "patient_data": {"age": 40, "symptoms": ["chest pain"]},
        "triage_result": {"urgency": "urgent"},
        "lab_result": None,
        "radiology_result": {"findings": []},
    })
    assert result.status == AgentStatus.PARTIAL
    assert "one or more upstream agent results were unavailable" in result.data["missing_information"]


def test_empty_input_is_error():
    agent = make_agent()
    result = agent.run({"patient_data": {}, "triage_result": None, "lab_result": None, "radiology_result": None})
    assert result.status == AgentStatus.ERROR
    assert result.errors[0].code == "EMPTY_INPUT"
