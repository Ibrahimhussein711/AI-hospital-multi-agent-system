from __future__ import annotations

from app.agents.lab.agent import LabAgent
from app.models.medgemma import DemoMedGemmaClient
from app.schemas.common import AgentStatus


def make_agent() -> LabAgent:
    return LabAgent(DemoMedGemmaClient())


def test_normal_values():
    agent = make_agent()
    result = agent.run({"patient_data": {"lab_results": [
        {"test": "Sodium", "value": 140, "unit": "mmol/L", "reference_range": "135-145"}
    ]}})
    assert result.status == AgentStatus.SUCCESS
    assert result.data["findings"][0]["status"] == "normal"
    assert result.data["abnormal_count"] == 0


def test_high_value():
    agent = make_agent()
    result = agent.run({"patient_data": {"lab_results": [
        {"test": "Glucose", "value": 260, "unit": "mg/dL", "reference_range": "70-140"}
    ]}})
    assert result.status == AgentStatus.SUCCESS
    assert result.data["findings"][0]["status"] == "high"
    assert result.data["abnormal_count"] == 1


def test_low_value_uses_default_reference_range():
    agent = make_agent()
    result = agent.run({"patient_data": {"lab_results": [{"test": "Hemoglobin", "value": 9.2, "unit": "g/dL"}]}})
    assert result.status == AgentStatus.SUCCESS
    assert result.data["findings"][0]["status"] == "low"


def test_default_ranges_cover_cardiac_pe_and_lactate_markers():
    agent = make_agent()
    result = agent.run({"patient_data": {"lab_results": [
        {"test": "Troponin I", "value": 2.8, "unit": "ng/mL"},
        {"test": "CK-MB", "value": 32.0, "unit": "ng/mL"},
        {"test": "D-Dimer", "value": 1850, "unit": "ng/mL"},
        {"test": "Lactate", "value": 4.2, "unit": "mmol/L"},
    ]}})
    assert result.status == AgentStatus.SUCCESS
    assert result.data["abnormal_count"] == 4
    assert all(finding["status"] == "high" for finding in result.data["findings"])


def test_demo_lab_interpretation_uses_abnormal_values():
    agent = make_agent()
    result = agent.run({"patient_data": {"lab_results": [
        {"test": "WBC", "value": 13.1, "unit": "10^3/uL"},
        {"test": "CRP", "value": 85, "unit": "mg/L"},
    ]}})
    assert result.status == AgentStatus.SUCCESS
    assert result.data["abnormal_count"] == 2
    assert "2 abnormal result(s) reviewed" in result.data["interpretation"]
    assert len(result.data["findings"][0]["possible_significance"] or "") > 0
    assert all(finding["possible_significance"] for finding in result.data["findings"])


def test_missing_reference_range_and_unknown_test():
    agent = make_agent()
    result = agent.run({"patient_data": {"lab_results": [{"test": "SomeExoticMarker", "value": 4.2}]}})
    assert result.status == AgentStatus.SUCCESS
    assert result.data["findings"][0]["status"] == "unknown"


def test_invalid_numeric_value_treated_as_unknown():
    agent = make_agent()
    result = agent.run({"patient_data": {"lab_results": [
        {"test": "Sodium", "value": None, "raw_value": "hemolyzed", "reference_range": "135-145"}
    ]}})
    assert result.status == AgentStatus.SUCCESS
    assert result.data["findings"][0]["status"] == "unknown"


def test_multiple_lab_results():
    agent = make_agent()
    result = agent.run({"patient_data": {"lab_results": [
        {"test": "Hemoglobin", "value": 9.0, "reference_range": "13.5-17.5"},
        {"test": "Potassium", "value": 6.2, "reference_range": "3.5-5.1"},
        {"test": "Sodium", "value": 140, "reference_range": "135-145"},
    ]}})
    assert result.status == AgentStatus.SUCCESS
    assert result.data["abnormal_count"] == 2
    assert len(result.data["findings"]) == 3


def test_no_lab_results_is_success_not_error():
    agent = make_agent()
    result = agent.run({"patient_data": {}})
    assert result.status == AgentStatus.SUCCESS
    assert result.data["findings"] == []
