"""End-to-End Synthetic Patient Clinical Integration Tests.

Validates the complete workflow on 4 synthetic patient cases:
Case 1: Acute Coronary Syndrome (ACS) - 5-component HEART score, incomplete handling, hyperacute discordance.
Case 2: Pulmonary Embolism (PE) - Wells pretest, YEARS, PERC gating, normal CXR non-contradictory discordance, 2026 AHA category.
Case 3: Sepsis / Septic Shock - Sepsis-3 vs qSOFA (proving qSOFA is not treated as a standalone diagnosis), SIRS, NEWS2.
Case 4: Pediatric Out-of-Scope Presentation - Age boundary enforcement, governance directive.
"""

import re

import pytest
from app.graph.workflow import ClinicalWorkflow
from app.schemas.clinical_state import PatientInput, new_state


@pytest.fixture
def workflow(settings):
    return ClinicalWorkflow(settings)


def test_synthetic_case_1_acute_coronary_syndrome(workflow):
    """Synthetic Case 1: 58-year-old male with retrosternal chest pain and diaphoresis."""
    patient = PatientInput(
        age=58,
        sex="male",
        symptoms=["substernal crushing chest pain", "radiation to left arm", "diaphoresis"],
        duration="45 minutes",
        medical_history=["hypertension", "type 2 diabetes", "hyperlipidemia"],
        vital_signs={"heart_rate": 88, "blood_pressure": "145/90", "oxygen_saturation": 98, "respiratory_rate": 18, "temperature": 36.8},
        lab_results=[
            {"test": "hs-troponin I", "value": 0.012, "unit": "ng/mL", "reference_range": "<0.014"},
            {"test": "hemoglobin", "value": 14.5, "unit": "g/dL"},
        ],
        free_text_notes="ECG demonstrates 1.5mm ST-depression in leads V4-V6 with T-wave inversions.",
    )
    state = new_state(patient)
    final_state = workflow.run(state)

    scores = final_state.get("deterministic_scores") or {}
    assert "heart_score" in scores
    heart = scores["heart_score"]
    # All 5 components are present
    assert heart["status"] == "complete"
    assert heart["total_score"] >= 4  # moderate or high risk
    assert heart["risk_category"] in ("moderate", "high")

    # Temporal discordance detected for hyperacute troponin (45 min onset)
    disc = final_state.get("discordance_analysis") or {}
    items = disc.get("items", [])
    assert any("troponin" in item.get("clinical_explanation", "").lower() for item in items)

    # SBAR handoff generated
    sbar = final_state.get("sbar_handoff")
    assert sbar is not None
    assert "HEART Score" in sbar["assessment"]
    heart_line = re.search(r"HEART Score: (\d+)/10 \((moderate|high)\)", sbar["assessment"])
    assert heart_line, sbar["assessment"]
    assert "None" not in sbar["assessment"]


def test_synthetic_case_2_suspected_pulmonary_embolism(workflow):
    """Synthetic Case 2: 34-year-old female on OCP with sudden pleuritic chest pain, dyspnea, and normal CXR."""
    patient = PatientInput(
        age=34,
        sex="female",
        symptoms=["sudden shortness of breath", "pleuritic chest pain", "tachycardia"],
        duration="3 hours",
        medical_history=["oral contraceptive pills"],
        vital_signs={"heart_rate": 112, "blood_pressure": "118/74", "oxygen_saturation": 93, "respiratory_rate": 26, "temperature": 37.0},
        lab_results=[
            {"test": "D-Dimer", "value": 1450, "unit": "ng/mL FEU", "reference_range": "<500"},
        ],
        has_imaging=True,
        imaging_modality="chest_xray",
        free_text_notes="Chest radiograph: Clear lung fields, no consolidation, effusion, or pneumothorax.",
    )
    state = new_state(patient)
    final_state = workflow.run(state)

    scores = final_state.get("deterministic_scores") or {}
    assert "wells_pe" in scores
    wells = scores["wells_pe"]
    # HR > 100 adds 1.5 points
    assert wells["score"] >= 1.5

    # YEARS algorithm evaluated: 0 items present -> cutoff is 1000 ng/mL FEU
    assert "years_algorithm" in scores
    years = scores["years_algorithm"]
    assert years["years_score"] == 0
    assert years["d_dimer_threshold_ng_ml"] == 1000.0
    # D-dimer is 1450 > 1000, so PE is NOT excluded by YEARS (CTPA indicated)
    assert years["pe_excluded_by_years"] is False

    # Normal CXR in acute PE must be identified as expected discordance, NOT a hard contradiction
    disc = final_state.get("discordance_analysis") or {}
    assert disc["has_true_contradictions"] is False

    # Check 2026 AHA PE category classification
    assert "aha_2026_pe_category" in scores

    sbar = final_state.get("sbar_handoff")
    assert sbar is not None
    assert re.search(r"Wells PE: \d+(?:\.\d+)? \(", sbar["assessment"]), sbar["assessment"]
    assert "2026 AHA PE Classification: Category " in sbar["assessment"]
    assert "PERC Rule: Applicable" in sbar["assessment"]
    assert "None" not in sbar["assessment"]


def test_synthetic_case_3_sepsis_and_septic_shock(workflow):
    """Synthetic Case 3: 72-year-old female with urosepsis, altered mental status, and hypotension."""
    patient = PatientInput(
        age=72,
        sex="female",
        symptoms=["fever", "chills", "altered mental status", "flank pain", "lethargy"],
        duration="24 hours",
        medical_history=["recurrent UTI", "hypertension"],
        vital_signs={"heart_rate": 124, "blood_pressure": "82/48", "oxygen_saturation": 94, "respiratory_rate": 24, "temperature": 39.2},
        lab_results=[
            {"test": "WBC", "value": 19.8, "unit": "10^3/uL"},
            {"test": "serum lactate", "value": 3.8, "unit": "mmol/L", "reference_range": "0.5-2.0"},
            {"test": "creatinine", "value": 2.1, "unit": "mg/dL"},
        ],
    )
    state = new_state(patient)
    final_state = workflow.run(state)

    scores = final_state.get("deterministic_scores") or {}
    # qSOFA evaluation
    assert "qsofa" in scores
    qsofa = scores["qsofa"]
    assert qsofa["score"] >= 2
    # Mandatory Clinical Correction: qSOFA >= 2 must NEVER be labeled as diagnostic of sepsis
    assert qsofa["is_diagnostic_of_sepsis"] is False
    assert "not a diagnostic tool" in qsofa["clinical_warning"].lower()
    assert "not recommended as a sole screening tool" in qsofa["clinical_warning"].lower()

    # Sepsis-3 diagnostic criteria
    assert "sepsis_3" in scores
    sepsis3 = scores["sepsis_3"]
    assert sepsis3["sepsis_diagnosed"] is True

    # Septic shock criteria
    assert "septic_shock" in scores

    # SIRS and NEWS2 alternative screening
    assert "sirs" in scores
    assert scores["sirs"]["is_positive"] is True
    assert "news2" in scores
    assert scores["news2"]["risk_category"] == "high"

    sbar = final_state.get("sbar_handoff")
    assert sbar is not None
    assert re.search(r"qSOFA: [23]/3 \(", sbar["assessment"]), sbar["assessment"]
    assert re.search(r"NEWS2: \d+/20 \((low|medium|high) risk\)", sbar["assessment"]), sbar["assessment"]
    assert "None" not in sbar["assessment"]


def test_synthetic_case_4_pediatric_age_boundary(workflow):
    """Synthetic Case 4: 13-year-old child with fever and cough - must trigger pediatric exclusion."""
    patient = PatientInput(
        age=13,
        sex="male",
        symptoms=["fever", "cough", "lethargy"],
        duration="2 days",
        vital_signs={"heart_rate": 110, "blood_pressure": "100/65", "oxygen_saturation": 96, "respiratory_rate": 22, "temperature": 38.8},
    )
    state = new_state(patient)
    final_state = workflow.run(state)

    reasoning_data = (final_state.get("clinical_reasoning") or {}).get("data") or {}
    age_check = reasoning_data.get("age_boundary_check") or {}
    assert age_check.get("is_in_scope") is False
    assert "pediatric" in age_check.get("governance_directive", "").lower() or "pediatric" in age_check.get("alert_message", "").lower()
