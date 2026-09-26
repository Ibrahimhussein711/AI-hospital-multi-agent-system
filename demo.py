#!/usr/bin/env python3
"""
Runnable demo: `python demo.py`

Runs one complete fake patient case (symptoms + lab + x-ray) through the
LangGraph Coordinator using ONLY Mock Agents, and prints the workflow steps,
the execution trace, and the final Physician Case Summary.

This proves, today, that:
    Patient Input -> Coordinator -> Agents -> Aggregation -> Final Summary
works end-to-end, without any real Agent being implemented.
"""

from __future__ import annotations

from schemas.patient import ImagingData, LabData, PatientData, VitalSigns
from schemas.trace import AgentStatus
from services.workflow_service import run_patient_workflow

BAR = "=" * 40
LINE = "-" * 40

STATUS_MARK = {
    AgentStatus.SUCCESS: "\u2713",  # checkmark
    AgentStatus.SKIPPED: "SKIPPED",
    AgentStatus.FAILED: "FAILED",
    AgentStatus.INVALID_OUTPUT: "INVALID",
}


def make_demo_patient() -> PatientData:
    return PatientData(
        patient_id="demo-patient-001",
        symptoms="chest pain, shortness of breath",
        medical_history="Hypertension, no known drug allergies.",
        vital_signs=VitalSigns(heart_rate=102, blood_pressure_systolic=145),
        lab_data=LabData(tests={"wbc": 14.2, "troponin": 0.09}),
        imaging_data=ImagingData(image_reference="demo/chest_xray_001.png"),
    )


def print_header():
    print(BAR)
    print("AI HOSPITAL MANAGEMENT")
    print("Ibrahim's Coordinator Demo")
    print(BAR)


def print_patient(patient: PatientData):
    print("\nPatient Data")
    print(LINE)
    print(f"Symptoms: {patient.symptoms}")
    print(f"Lab: {'Available' if patient.lab_data else 'Not available'}")
    print(f"X-ray: {'Available' if patient.imaging_data else 'Not available'}")


def print_workflow_steps(trace):
    print("\nWorkflow")
    print(LINE)
    step_labels = {
        "triage": "Triage",
        "laboratory": "Laboratory",
        "radiology": "Radiology",
        "clinical_reasoning": "Clinical Reasoning",
        "medical_rag": "Medical RAG",
        "final_summary": "Final Summary",
    }
    for i, entry in enumerate(trace, start=1):
        label = step_labels.get(entry.agent_name, entry.agent_name)
        mark = STATUS_MARK.get(entry.status, entry.status)
        print(f"[{i}] {label:<20} {mark}")


def print_trace(trace):
    print("\nExecution Trace")
    print(LINE)
    for entry in trace:
        print(f"Agent: {entry.agent_name}")
        print(f"Status: {entry.status.value.upper()}")
        print(f"Duration: {entry.duration_ms:.2f} ms" if entry.duration_ms is not None else "Duration: n/a")
        if entry.error:
            print(f"Error: {entry.error}")
        print()


def print_final_summary(summary):
    print("Final Physician Summary")
    print(LINE)
    if summary is None:
        print("(no summary produced)")
        return
    print(f"Priority: {summary.priority.value}")
    print(f"Findings: {summary.findings}")
    print("Differential possibilities:")
    for d in summary.differential_possibilities:
        print(f"  - {d.condition} (confidence={d.confidence})")
    print("Supporting evidence:")
    for e in summary.supporting_evidence:
        print(f"  - {e}")
    print("Medical references:")
    for r in summary.medical_references:
        print(f"  - {r.text} [source: {r.source}]")


def main():
    print_header()
    patient = make_demo_patient()
    print_patient(patient)

    final_state = run_patient_workflow(patient)

    print_workflow_steps(final_state["execution_trace"])
    print()
    print_trace(final_state["execution_trace"])
    print_final_summary(final_state.get("final_summary"))

    print()
    print(BAR)
    print(f"WORKFLOW {final_state['workflow_status'].upper()}")
    print(BAR)


if __name__ == "__main__":
    main()
