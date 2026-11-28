from __future__ import annotations

from app.graph.workflow import ClinicalWorkflow
from app.schemas.clinical_state import PatientInput, new_state


def test_full_pipeline_runs_end_to_end(settings):
    workflow = ClinicalWorkflow(settings)
    patient = PatientInput(
        age=61,
        sex="female",
        symptoms=["chest pain", "shortness of breath"],
        duration="1 hour",
        medical_history=["hypertension"],
        vital_signs={"heart_rate": 118, "blood_pressure": "160/100", "oxygen_saturation": 91},
        lab_results=[{"test": "Hemoglobin", "value": 9.8, "reference_range": "13.5-17.5"}],
    )
    state = new_state(patient)
    final_state = workflow.run(state)

    assert final_state["triage_result"]["status"] == "success"
    assert final_state["triage_result"]["data"]["urgency"] == "emergency"
    assert final_state["lab_result"]["status"] == "success"
    assert final_state["radiology_result"]["status"] == "success"  # no imaging -> success, image_present False
    assert final_state["clinical_reasoning"]["status"] in ("success", "partial")
    assert final_state["rag_result"]["status"] in ("success", "partial")
    assert final_state["final_response"]["status"] == "success"
    assert "summary" in final_state["final_response"]["data"]

    # Every node should have left a trace entry (docs/architecture.md #25).
    trace_nodes = {t["node"] for t in final_state["trace"]}
    assert {"triage", "lab", "radiology", "clinical_reasoning", "medical_rag", "final"}.issubset(trace_nodes)


def test_pipeline_handles_minimal_input(settings):
    workflow = ClinicalWorkflow(settings)
    patient = PatientInput(symptoms=["mild headache"])
    state = new_state(patient)
    final_state = workflow.run(state)

    assert final_state["final_response"]["status"] == "success"
    assert final_state["errors"] == []
