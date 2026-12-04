#!/usr/bin/env python3
"""
Runnable end-to-end demo: `python demo.py [--real]`

Runs one synthetic ACS case through the current LangGraph pipeline and prints
the execution trace, deterministic risk scores, and the final physician
summary. Without --real the deterministic offline demo backends are used, so
the command works with no GPU, credentials, or network access.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from app.config import get_settings
from app.graph.workflow import ClinicalWorkflow
from app.rag.ingestion import ingest_path
from app.schemas.clinical_state import PatientInput, new_state

BAR = "=" * 68
LINE = "-" * 68

STEP_LABELS = {
    "triage": "Triage",
    "lab": "Laboratory",
    "radiology": "Radiology",
    "reasoning": "Clinical Reasoning",
    "medical_rag": "Medical RAG",
    "final": "Final Summary",
}


def make_demo_patient() -> PatientInput:
    return PatientInput(
        case_id="demo-acs-001",
        age=58,
        sex="male",
        symptoms=[
            "substernal crushing chest pain",
            "radiation to left arm",
            "diaphoresis",
            "shortness of breath",
        ],
        duration="45 minutes",
        medical_history=["hypertension", "type 2 diabetes"],
        medications=["aspirin"],
        vital_signs={
            "heart_rate": 102,
            "blood_pressure": "145/90",
            "temperature": 36.8,
            "oxygen_saturation": 96,
            "respiratory_rate": 20,
        },
        lab_results=[
            {"test": "Troponin I", "value": 2.8, "unit": "ng/mL"},
            {"test": "CK-MB", "value": 32.0, "unit": "ng/mL"},
            {"test": "WBC", "value": 12.4, "unit": "10^3/uL"},
        ],
        free_text_notes="ECG demonstrates ST depression in leads V4-V6.",
    )


def print_header(mode: str) -> None:
    print(BAR)
    print("MEDORA · AI HOSPITAL MULTI-AGENT SYSTEM")
    print(f"End-to-End Demo ({mode.upper()} BACKENDS)")
    print(BAR)


def print_patient(patient: PatientInput) -> None:
    print("\nPatient")
    print(LINE)
    print(f"Case: {patient.case_id}")
    print(f"Age/Sex: {patient.age} / {patient.sex}")
    print(f"Symptoms: {', '.join(patient.symptoms) or '(none)'}")
    print(f"Labs: {len(patient.lab_results)} provided")
    print(f"Imaging: {'yes' if patient.has_imaging else 'no'}")


def print_trace(trace: list[dict]) -> None:
    print("\nWorkflow")
    print(LINE)
    for index, entry in enumerate(trace, start=1):
        label = STEP_LABELS.get(entry.get("node"), entry.get("node", "unknown"))
        status = str(entry.get("status", "unknown")).upper()
        duration = entry.get("duration_ms")
        duration_text = f"{duration:.2f} ms" if isinstance(duration, (int, float)) else "n/a"
        print(f"[{index}] {label:<22} {status:<8} {duration_text}")


def print_summary(final_state: dict) -> None:
    final_response = final_state.get("final_response") or {}
    data = final_response.get("data") or {}
    print("\nFinal Physician Summary")
    print(LINE)
    if not data:
        print("(no summary produced)")
        return

    print(f"Status: {final_response.get('status', 'unknown')}")
    print(f"Summary: {data.get('summary', '(none)')}")

    print("\nKey findings:")
    for finding in data.get("key_findings") or []:
        print(f"  - {finding}")

    print("\nEvidence:")
    for evidence in data.get("evidence") or []:
        source = evidence.get("source", "unknown")
        organization = evidence.get("issuing_organization") or "unattributed source"
        version = evidence.get("guideline_version")
        suffix = f" v{version}" if version else ""
        print(f"  - {organization}: {source}{suffix} (score={evidence.get('score', 0.0)})")

    print("\nRecommended next steps:")
    for step in data.get("recommended_next_steps_for_clinician_review") or []:
        print(f"  - {step}")


def print_sbar(final_state: dict) -> None:
    data = (final_state.get("final_response") or {}).get("data") or {}
    sbar = final_state.get("sbar_handoff") or data.get("sbar_handoff")
    if not sbar:
        return
    print("\nSBAR Handoff")
    print(LINE)
    for key in ("situation", "background", "assessment", "recommendation"):
        print(f"{key.title()}: {sbar.get(key, '')}")


def print_scores(final_state: dict) -> None:
    scores = final_state.get("deterministic_scores") or {}
    if not scores:
        return
    print("\nDeterministic Risk Scores")
    print(LINE)
    for name in scores:
        print(f"  - {name}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Medora multi-agent demo")
    parser.add_argument(
        "--real",
        action="store_true",
        help="Use the real backends configured via environment variables instead of the offline demo backends.",
    )
    args = parser.parse_args()

    settings = get_settings()
    if args.real:
        if settings.medgemma_backend == "demo":
            parser.error(
                "--real requires a real MEDGEMMA_BACKEND (groq, huggingface_local, "
                "huggingface_api, or ollama) and its credentials to be configured."
            )
        settings = settings.model_copy(update={"demo_mode": False})
    elif not settings.qdrant_url:
        # Embedded Qdrant takes an exclusive file lock, so the CLI demo cannot
        # share the API server's local store. Use a separate demo store and
        # populate it on first run, so `python demo.py` works while the server
        # is running too.
        demo_store = Path(settings.qdrant_local_path).parent / "qdrant_local_demo"
        settings = settings.model_copy(update={"qdrant_local_path": str(demo_store)})

    workflow = ClinicalWorkflow(settings)
    if not settings.qdrant_url and workflow.rag_agent._retriever.knowledge_base_size() == 0:  # noqa: SLF001
        kb_dir = Path(__file__).resolve().parent / "data" / "knowledge_base"
        if kb_dir.exists():
            print(f"Populating demo knowledge base from {kb_dir} (first run)...")
            ingest_path(kb_dir, settings)

    patient = make_demo_patient()

    print_header("real" if args.real else "demo")
    print_patient(patient)

    final_state = workflow.run(new_state(patient))

    print_trace(final_state.get("trace", []))
    print_scores(final_state)
    print_summary(final_state)
    print_sbar(final_state)

    if final_state.get("errors"):
        print("\nErrors")
        print(LINE)
        for error in final_state["errors"]:
            print(f"  - {error}")

    status = (final_state.get("final_response") or {}).get("status", "unknown")
    print()
    print(BAR)
    print(f"WORKFLOW {str(status).upper()}")
    print(BAR)


if __name__ == "__main__":
    main()
