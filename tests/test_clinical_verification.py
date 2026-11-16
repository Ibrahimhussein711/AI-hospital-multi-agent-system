"""Unit tests for Clinical Verification Engine.

Tests:
1. Age boundary enforcement (pediatric exclusion for adult pathways).
2. Clinical discordance detection (normal CXR in PE is non-contradictory discordance;
   hyperacute troponin discordance; true factual contradictions).
3. Pathway-conditional missing data evaluation (D-dimer not mandatory for non-PE;
   troponin/ECG critical for ACS; lactate critical for Sepsis).
"""

import pytest
from app.clinical_verification.age_boundary_checker import (
    AgeBoundaryCheckResult,
    check_age_boundary,
)
from app.clinical_verification.discordance_detector import (
    DiscordanceItem,
    DiscordanceAnalysisResult,
    analyze_clinical_discordance,
)
from app.clinical_verification.missing_data_engine import (
    MissingDataItem,
    MissingDataAnalysisResult,
    evaluate_missing_pathway_data,
)


class TestAgeBoundaryChecker:
    def test_adult_age_passes_all_pathways(self):
        res = check_age_boundary(age=55, pathway="PE")
        assert res.is_in_scope is True
        assert res.patient_age == 55
        assert res.minimum_age == 18

    def test_pediatric_age_rejected_for_adult_pe(self):
        res = check_age_boundary(age=15, pathway="PE")
        assert res.is_in_scope is False
        assert "not apply adult pe decision rules" in res.alert_message.lower()
        assert res.minimum_age == 18

    def test_pediatric_age_rejected_for_acs(self):
        res = check_age_boundary(age=17, pathway="ACS")
        assert res.is_in_scope is False
        assert res.minimum_age == 18
        assert "coronary artery disease is rare in pediatric" in res.alert_message.lower()

    def test_sepsis_nice_age_boundary(self):
        # NICE NG253 adult/young person boundary is >= 16
        res_child = check_age_boundary(age=14, pathway="Sepsis")
        assert res_child.is_in_scope is False
        assert res_child.minimum_age == 16

        res_young_adult = check_age_boundary(age=16, pathway="Sepsis")
        assert res_young_adult.is_in_scope is True
        assert res_young_adult.minimum_age == 16

    def test_missing_age_flags_governance_directive(self):
        res = check_age_boundary(age=None, pathway="General")
        assert res.is_in_scope is False
        assert "request and verify patient age" in res.governance_directive.lower()


class TestDiscordanceDetector:
    def test_normal_cxr_with_suspected_pe_is_expected_discordance_not_contradiction(self):
        """A normal chest X-ray does NOT rule out or contradict pulmonary embolism.
        Most acute PE patients present with clear or non-specific chest radiographs.
        """
        result = analyze_clinical_discordance(
            symptoms=["acute pleuritic chest pain", "severe dyspnea"],
            vitals={"hr": 112, "spo2": 89},
            labs=[{"test": "d_dimer", "value": 1200}],
            imaging_impression="Normal clear lungs, no acute cardiopulmonary process",
            imaging_modality="chest_xray",
            suspected_pathways=["PE"],
        )
        assert isinstance(result, DiscordanceAnalysisResult)
        # Must NOT flag as true contradiction
        assert result.has_true_contradictions is False
        # Must identify expected clinical discordance
        cxr_items = [item for item in result.items if item.item_type == "clinical_discordance"]
        assert len(cxr_items) >= 1
        assert "pulmonary embolism" in cxr_items[0].clinical_explanation.lower()
        assert "does not contradict pe" in cxr_items[0].clinical_explanation.lower()

    def test_hyperacute_chest_pain_with_normal_troponin_is_temporal_discordance(self):
        """Chest pain onset 45 minutes ago with initial normal hs-cTn is expected temporal discordance,
        not a contradiction ruling out ACS. Needs serial repeat.
        """
        result = analyze_clinical_discordance(
            symptoms=["substernal chest pain", "left arm radiation"],
            vitals={"hr": 78, "spo2": 98},
            labs=[{"test": "hs-troponin I", "value": 0.01}],
            imaging_impression="No acute findings",
            imaging_modality="chest_xray",
            duration_minutes=45.0,
            suspected_pathways=["ACS"],
        )
        assert result.has_true_contradictions is False
        timing_items = [item for item in result.items if "troponin" in item.finding_b.lower()]
        assert len(timing_items) >= 1
        assert timing_items[0].item_type == "clinical_discordance"
        assert "repeat troponin" in timing_items[0].diagnostic_resolution.lower()

    def test_genuine_contradiction_detected(self):
        """Detect true factual contradictions (e.g. documentation stating alert/energetic vs profound hypotension)."""
        result = analyze_clinical_discordance(
            symptoms=["fever", "patient is alert and energetic"],
            vitals={"bp": "65/40", "hr": 120, "spo2": 96},
            labs=[{"test": "lactate", "value": 4.5}],
            suspected_pathways=["Sepsis"],
        )
        assert result.has_true_contradictions is True
        contra_items = [item for item in result.items if item.is_true_contradiction]
        assert len(contra_items) >= 1
        assert contra_items[0].item_type == "factual_contradiction"


class TestMissingDataEngine:
    def test_pe_pathway_requires_ddimer_when_no_imaging(self):
        """In suspected PE without imaging, D-dimer is identified as missing."""
        result = evaluate_missing_pathway_data(
            symptoms=["acute dyspnea", "pleuritic chest pain"],
            vitals={"spo2": 92, "hr": 105},
            labs=[{"test": "hemoglobin", "value": 13.5}],
            has_imaging=False,
        )
        assert "PE" in result.suspected_pathways
        missing_params = [m.parameter for m in result.missing_items]
        assert any("d-dimer" in p.lower() for p in missing_params)

    def test_isolated_acs_pathway_does_not_require_ddimer(self):
        """In isolated ACS pathway, D-dimer is NOT demanded."""
        result = evaluate_missing_pathway_data(
            symptoms=["substernal crushing chest pain", "jaw radiation"],
            vitals={"hr": 80, "spo2": 98},
            labs=[{"test": "cardiac troponin I", "value": 2.5}],
            has_imaging=False,
        )
        assert "ACS" in result.suspected_pathways
        assert "PE" not in result.suspected_pathways
        missing_params = [m.parameter for m in result.missing_items]
        # D-dimer should NOT be asked for ACS
        assert not any("d-dimer" in p.lower() for p in missing_params)
        # ECG is flagged as critical for chest pain
        assert any("ecg" in p.lower() or "electrocardiogram" in p.lower() for p in missing_params)

    def test_sepsis_pathway_requires_lactate_and_bp(self):
        """In suspected sepsis, serum lactate and blood pressure are critical."""
        result = evaluate_missing_pathway_data(
            symptoms=["fever", "chills", "altered mental status"],
            vitals={"hr": 115, "temp": 39.2},  # missing bp
            labs=[{"test": "wbc", "value": 18.2}],  # missing lactate
            has_imaging=False,
        )
        assert "Sepsis" in result.suspected_pathways
        assert result.has_critical_missing is True
        missing_params = [m.parameter for m in result.missing_items]
        assert any("lactate" in p.lower() for p in missing_params)
        assert any("blood pressure" in p.lower() for p in missing_params)
        # D-dimer should NOT be asked for isolated sepsis
        assert not any("d-dimer" in p.lower() for p in missing_params)
