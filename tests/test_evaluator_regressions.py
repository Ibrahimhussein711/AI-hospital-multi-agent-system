"""Regression tests for keyword-matching bugs in the clinical pathway evaluator."""

from app.clinical_verification.evaluator import run_clinical_pathway_evaluation

ACS_PATIENT = {
    "age": 58,
    "sex": "male",
    "symptoms": ["chest pain radiating to left arm", "sweating", "shortness of breath"],
    "medical_history": ["hypertension", "diabetes"],
    "vital_signs": {
        "heart_rate": 112,
        "blood_pressure": "150/95",
        "temperature": 37.1,
        "oxygen_saturation": 93,
        "respiratory_rate": 24,
    },
    "lab_results": [{"test": "troponin", "value": 0.8, "unit": "ng/mL"}],
}


def _scores(patient):
    return run_clinical_pathway_evaluation(patient)["deterministic_scores"]


def test_hypertension_does_not_count_as_pe_most_likely():
    # "pe" is a substring of "hypertension"; it must not add the +3 Wells item.
    wells = _scores(ACS_PATIENT)["wells_pe"]
    assert "pe_most_likely" not in wells["items_breakdown"]
    assert wells["score"] == 1.5  # tachycardia only


def test_explicit_pe_mention_still_counts():
    patient = {**ACS_PATIENT, "symptoms": ["shortness of breath", "suspected PE"], "medical_history": []}
    wells = _scores(patient)["wells_pe"]
    assert wells["items_breakdown"].get("pe_most_likely") == 3.0


def test_radiating_pain_and_sweating_score_as_highly_suspicious_history():
    heart = _scores(ACS_PATIENT)["heart_score"]
    assert heart["components"]["history"] == 2


def test_aha_pe_category_is_provisional_when_pe_not_confirmed():
    category = _scores(ACS_PATIENT)["aha_2026_pe_category"]
    assert category["pe_confirmed"] is False
    assert "provisional" in category["title"].lower()
    assert category["clinical_management"].startswith("PE is suspected, not confirmed")


def test_aha_pe_category_is_definitive_when_pe_confirmed():
    patient = {**ACS_PATIENT, "free_text_notes": "CTPA: filling defect in the right lower lobe artery."}
    category = _scores(patient)["aha_2026_pe_category"]
    assert category["pe_confirmed"] is True
    assert "provisional" not in category["title"].lower()


def test_normal_temperature_without_infection_signs_is_not_suspected_infection():
    sepsis3 = _scores(ACS_PATIENT)["sepsis_3"]
    assert sepsis3["infection_suspected"] is False


def test_fever_marks_infection_suspected():
    patient = {**ACS_PATIENT, "vital_signs": {**ACS_PATIENT["vital_signs"], "temperature": 38.9}}
    assert _scores(patient)["sepsis_3"]["infection_suspected"] is True
