"""
Coordinator / Orchestration test suite.

Maps 1:1 onto the 6 scenarios Ibrahim asked for (Step 18 / A):
    TEST 1 -> Full routing
    TEST 2 -> Conditional routing / skipping Radiology
    TEST 3 -> Missing-data handling
    TEST 4 -> Agent failure handling
    TEST 5 -> Schema validation
    TEST 6 -> End-to-End workflow
"""

from __future__ import annotations

from graph.nodes import AgentBundle
from mocks.mock_clinical import MockClinicalReasoningAgent
from mocks.mock_final_summary import MockFinalSummaryAgent
from mocks.mock_lab import MockLabAgent
from mocks.mock_radiology import MockRadiologyAgent
from mocks.mock_rag import MockRAGAgent
from mocks.mock_triage import MockTriageAgent
from schemas.trace import AgentStatus
from services.workflow_service import default_mock_bundle, run_patient_workflow


def _statuses_for(trace, agent_name: str) -> list[AgentStatus]:
    return [e.status for e in trace if e.agent_name == agent_name]


# ---------------------------------------------------------------------------
# TEST 1 -- Full patient case: Symptoms + Lab + X-ray
# ---------------------------------------------------------------------------


def test_full_workflow_runs_all_agents(patient_full):
    result = run_patient_workflow(patient_full)

    assert result["workflow_status"] == "completed"
    assert result["final_summary"] is not None
    assert result["execution_trace"], "execution trace must not be empty"
    assert result["errors"] == []

    for agent_name in (
        "triage",
        "laboratory",
        "radiology",
        "clinical_reasoning",
        "medical_rag",
        "final_summary",
    ):
        assert AgentStatus.SUCCESS in _statuses_for(result["execution_trace"], agent_name), (
            f"expected {agent_name} to succeed"
        )

    assert result["lab_result"] is not None
    assert result["radiology_result"] is not None


# ---------------------------------------------------------------------------
# TEST 2 -- No X-ray: Radiology must not execute
# ---------------------------------------------------------------------------


def test_no_xray_skips_radiology(patient_no_xray):
    result = run_patient_workflow(patient_no_xray)

    assert result["workflow_status"] == "completed"
    assert result["radiology_result"] is None

    radiology_statuses = _statuses_for(result["execution_trace"], "radiology")
    assert AgentStatus.SKIPPED in radiology_statuses
    assert AgentStatus.SUCCESS not in radiology_statuses  # radiology_called == False

    # Lab was available, so it must have run.
    assert result["lab_result"] is not None
    assert AgentStatus.SUCCESS in _statuses_for(result["execution_trace"], "laboratory")


# ---------------------------------------------------------------------------
# TEST 3 -- Symptoms only: Lab and Radiology both skipped, no crash
# ---------------------------------------------------------------------------


def test_symptoms_only_handles_missing_data_safely(patient_symptoms_only):
    result = run_patient_workflow(patient_symptoms_only)

    assert result["workflow_status"] == "completed"
    assert result["lab_result"] is None
    assert result["radiology_result"] is None

    assert AgentStatus.SKIPPED in _statuses_for(result["execution_trace"], "laboratory")
    assert AgentStatus.SKIPPED in _statuses_for(result["execution_trace"], "radiology")

    # Triage and Clinical Reasoning still ran on symptoms alone.
    assert AgentStatus.SUCCESS in _statuses_for(result["execution_trace"], "triage")
    assert AgentStatus.SUCCESS in _statuses_for(
        result["execution_trace"], "clinical_reasoning"
    )
    # A final summary is still produced -- degraded, but not crashed.
    assert result["final_summary"] is not None


# ---------------------------------------------------------------------------
# TEST 4 -- Agent failure: Lab Agent raises an exception
# ---------------------------------------------------------------------------


def test_agent_failure_is_recorded_and_workflow_continues(patient_full):
    agents = AgentBundle(
        triage=MockTriageAgent(),
        lab=MockLabAgent(fail=True),
        radiology=MockRadiologyAgent(),
        clinical_reasoning=MockClinicalReasoningAgent(),
        rag=MockRAGAgent(),
        final_summary=MockFinalSummaryAgent(),
    )

    result = run_patient_workflow(patient_full, agents=agents)

    # The failure must be visible, not hidden.
    assert any(e.agent_name == "laboratory" for e in result["errors"])
    assert AgentStatus.FAILED in _statuses_for(result["execution_trace"], "laboratory")

    # Lab failure is non-critical (per config.settings) -> workflow continues.
    assert result["workflow_status"] == "completed"
    assert result["lab_result"] is None
    assert result["final_summary"] is not None


# ---------------------------------------------------------------------------
# TEST 5 -- Invalid Agent output: schema validation must catch it
# ---------------------------------------------------------------------------


def test_invalid_agent_output_is_caught_by_schema_validation(patient_full):
    agents = AgentBundle(
        triage=MockTriageAgent(),
        lab=MockLabAgent(return_invalid=True),
        radiology=MockRadiologyAgent(),
        clinical_reasoning=MockClinicalReasoningAgent(),
        rag=MockRAGAgent(),
        final_summary=MockFinalSummaryAgent(),
    )

    result = run_patient_workflow(patient_full, agents=agents)

    assert AgentStatus.INVALID_OUTPUT in _statuses_for(result["execution_trace"], "laboratory")
    assert any(e.agent_name == "laboratory" for e in result["errors"])
    # The invalid output must never propagate into lab_result.
    assert result["lab_result"] is None
    # Workflow still completes (invalid output on a non-critical Agent).
    assert result["workflow_status"] == "completed"


# ---------------------------------------------------------------------------
# TEST 6 -- Full End-to-End: verify all major state sections exist
# ---------------------------------------------------------------------------


def test_end_to_end_state_has_all_major_sections(patient_full):
    result = run_patient_workflow(patient_full)

    for key in (
        "triage_result",
        "lab_result",
        "radiology_result",
        "clinical_reasoning",
        "rag_result",
        "final_summary",
        "execution_trace",
        "errors",
    ):
        assert key in result, f"expected '{key}' in final state"

    summary = result["final_summary"]
    assert summary.priority is not None
    assert summary.findings
    assert isinstance(summary.differential_possibilities, list)
    assert isinstance(summary.medical_references, list)


def test_default_mock_bundle_is_usable_directly():
    bundle = default_mock_bundle()
    assert isinstance(bundle, AgentBundle)
