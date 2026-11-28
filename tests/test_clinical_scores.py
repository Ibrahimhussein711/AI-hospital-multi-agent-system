"""
Unit tests for Medora Deterministic Clinical Scoring Engines.

Tests clinical correctness, boundary conditions, missing inputs, and guideline constraints
for HEART, Wells PE, PERC, YEARS, Age-adjusted D-dimer, qSOFA, NEWS2, SIRS, Sepsis-3,
and 2026 AHA/ACC PE Categories.
"""

import pytest
from app.clinical_scores.heart_score import (
    HeartScoreInput,
    calculate_heart_score,
)
from app.clinical_scores.pe_pathway import (
    PERCInput,
    WellsPEInput,
    calculate_age_adjusted_ddimer_cutoff,
    calculate_wells_pe,
    classify_2026_aha_pe_category,
    evaluate_perc_rule,
    evaluate_years_algorithm,
)
from app.clinical_scores.sepsis_pathway import (
    calculate_news2,
    calculate_qsofa,
    calculate_sirs,
    evaluate_sepsis3_criteria,
    evaluate_septic_shock_criteria,
)


# =====================================================================
# 1. HEART SCORE TESTS
# =====================================================================

def test_heart_score_complete_low_risk():
    inp = HeartScoreInput(
        history_score=1,
        ecg_score=0,
        age=42,  # 0 pts
        risk_factors_score=1,
        troponin_value=0.02,  # <= 0.04 URL -> 0 pts
        troponin_url=0.04,
    )
    res = calculate_heart_score(inp)
    assert res.status == "complete"
    assert res.total_score == 2
    assert res.risk_category == "low"
    assert res.components["history"] == 1
    assert res.components["ecg"] == 0
    assert res.components["age"] == 0
    assert res.components["risk_factors"] == 1
    assert res.components["troponin"] == 0


def test_heart_score_complete_moderate_risk():
    inp = HeartScoreInput(
        history_score=1,
        ecg_score=1,
        age=58,  # 1 pt (45-64)
        risk_factors_score=2,
        troponin_value=0.06,  # 1-2x URL (0.04 - 0.08) -> 1 pt
        troponin_url=0.04,
    )
    res = calculate_heart_score(inp)
    assert res.status == "complete"
    assert res.total_score == 6
    assert res.risk_category == "moderate"


def test_heart_score_complete_high_risk():
    inp = HeartScoreInput(
        history_score=2,
        ecg_score=2,
        age=71,  # 2 pts (>=65)
        risk_factors_score=2,
        troponin_value=0.50,  # > 2x URL -> 2 pts
        troponin_url=0.04,
    )
    res = calculate_heart_score(inp)
    assert res.status == "complete"
    assert res.total_score == 10
    assert res.risk_category == "high"


def test_heart_score_incomplete_when_troponin_missing():
    inp = HeartScoreInput(
        history_score=2,
        ecg_score=1,
        age=68,
        risk_factors_score=2,
        troponin_value=None,  # Missing!
    )
    res = calculate_heart_score(inp)
    assert res.status == "incomplete"
    assert res.total_score is None
    assert res.risk_category is None
    assert "Troponin" in res.missing_components
    assert "INCOMPLETE" in res.clinical_recommendation
    assert "do not assign a definitive risk category" in res.clinical_recommendation


def test_heart_score_incomplete_when_ecg_missing():
    inp = HeartScoreInput(
        history_score=1,
        ecg_score=None,  # Missing!
        age=50,
        risk_factors_score=1,
        troponin_value=0.03,
    )
    res = calculate_heart_score(inp)
    assert res.status == "incomplete"
    assert res.total_score is None
    assert "ECG" in res.missing_components


# =====================================================================
# 2. PULMONARY EMBOLISM (PE) TESTS
# =====================================================================

def test_wells_pe_unlikely_low():
    inp = WellsPEInput(
        dvt_clinical_signs=False,
        pe_most_likely_or_equal=False,
        heart_rate=88,
        immobilization_or_surgery=False,
        previous_dvt_pe=False,
        hemoptysis=False,
        active_malignancy=False,
    )
    res = calculate_wells_pe(inp)
    assert res.score == 0.0
    assert res.two_tier_category == "unlikely"
    assert res.three_tier_category == "low"


def test_wells_pe_likely():
    inp = WellsPEInput(
        dvt_clinical_signs=True,  # 3.0
        pe_most_likely_or_equal=True,  # 3.0
        heart_rate=112,  # 1.5
    )
    res = calculate_wells_pe(inp)
    assert res.score == 7.5
    assert res.two_tier_category == "likely"
    assert res.three_tier_category == "high"


def test_perc_rule_negative_in_low_pretest():
    inp = PERCInput(
        age=34,
        heart_rate=78,
        spo2_room_air=99,
        unilateral_leg_swelling=False,
        hemoptysis=False,
        recent_surgery_or_trauma=False,
        prior_dvt_pe=False,
        hormone_or_estrogen_use=False,
        pretest_probability="low",
    )
    res = evaluate_perc_rule(inp)
    assert res.applicable is True
    assert res.pe_ruled_out is True
    assert res.criteria_met_count == 8


def test_perc_rule_gated_when_pretest_not_low():
    inp = PERCInput(
        age=34,
        heart_rate=78,
        spo2_room_air=99,
        pretest_probability="moderate",  # High/Moderate pretest!
    )
    res = evaluate_perc_rule(inp)
    assert res.applicable is False
    assert res.pe_ruled_out is False
    assert "NOT applicable" in res.clinical_recommendation


def test_years_algorithm_zero_items():
    res = evaluate_years_algorithm(
        dvt_signs=False,
        hemoptysis=False,
        pe_most_likely=False,
        d_dimer_value_feu=800.0,
    )
    assert res.years_score == 0
    assert res.d_dimer_threshold_ng_ml == 1000.0
    assert res.pe_excluded_by_years is True


def test_years_algorithm_with_items():
    res = evaluate_years_algorithm(
        dvt_signs=True,
        hemoptysis=False,
        pe_most_likely=True,
        d_dimer_value_feu=800.0,
    )
    assert res.years_score == 2
    assert res.d_dimer_threshold_ng_ml == 500.0
    assert res.pe_excluded_by_years is False  # 800 > 500


def test_age_adjusted_ddimer():
    assert calculate_age_adjusted_ddimer_cutoff(42) == 500.0
    assert calculate_age_adjusted_ddimer_cutoff(50) == 500.0
    assert calculate_age_adjusted_ddimer_cutoff(68) == 680.0
    assert calculate_age_adjusted_ddimer_cutoff(85) == 850.0


def test_classify_2026_aha_pe_categories():
    # Category A: Massive / Hypotensive
    res_a = classify_2026_aha_pe_category(systolic_bp=82.0)
    assert res_a.category == "A"
    assert "Category A" in res_a.title

    # Category B: Submassive / Both RV strain and Biomarkers
    res_b = classify_2026_aha_pe_category(
        systolic_bp=125.0,
        rv_dysfunction_echo_or_ct=True,
        troponin_or_bnp_elevated=True,
    )
    assert res_b.category == "B"

    # Category C: Intermediate-Low / Only one positive
    res_c = classify_2026_aha_pe_category(
        systolic_bp=125.0,
        rv_dysfunction_echo_or_ct=True,
        troponin_or_bnp_elevated=False,
    )
    assert res_c.category == "C"

    # Category D: Low Risk
    res_d = classify_2026_aha_pe_category(
        systolic_bp=120.0,
        rv_dysfunction_echo_or_ct=False,
        troponin_or_bnp_elevated=False,
    )
    assert res_d.category == "D"


# =====================================================================
# 3. SEPSIS & SEPTIC SHOCK TESTS
# =====================================================================

def test_qsofa_never_diagnostic_of_sepsis():
    res = calculate_qsofa(
        respiratory_rate=24.0,  # 1
        systolic_bp=92.0,       # 1
        altered_mentation_or_gcs_lt_15=True,  # 1
    )
    assert res.score == 3
    assert res.is_positive is True
    # MUST NEVER BE DIAGNOSTIC OF SEPSIS
    assert res.is_diagnostic_of_sepsis is False
    assert "NOT a diagnostic tool" in res.clinical_warning


def test_sirs_calculation():
    # Positive SIRS (HR > 90 and RR > 20)
    res = calculate_sirs(
        temperature_c=37.2,
        heart_rate=105.0,
        respiratory_rate=24.0,
        wbc_count=8.5,
    )
    assert res.is_positive is True
    assert res.score == 2


def test_news2_calculation():
    # Severe acute illness NEWS2 >= 7
    res = calculate_news2(
        respiratory_rate=26.0,   # 3 pts
        spo2=90.0,              # 3 pts
        on_supplemental_oxygen=True,  # 2 pts
        systolic_bp=95.0,       # 2 pts
        pulse_rate=115.0,       # 2 pts
        consciousness_not_alert=True, # 3 pts
        temperature_c=38.8,     # 1 pt
    )
    assert res.score >= 7
    assert res.risk_category == "high"


def test_sepsis3_criteria_evaluation():
    # Infection + acute organ dysfunction = Sepsis
    res = evaluate_sepsis3_criteria(
        suspected_or_documented_infection=True,
        acute_sofa_increase_ge_2=True,
        organ_failure_markers=["Acute renal injury (Cr 2.4)", "Hypoxia (P/F < 250)"],
    )
    assert res.sepsis_diagnosed is True
    assert "SEPSIS-3 CRITERIA MET" in res.clinical_narrative


def test_septic_shock_dual_criteria():
    # Sepsis + Vasopressors + Lactate > 2.0 = Septic Shock
    res = evaluate_septic_shock_criteria(
        sepsis_confirmed=True,
        vasopressors_required_for_map_ge_65=True,
        serum_lactate_mmol_l=3.8,
        adequate_fluid_resuscitation_given=True,
    )
    assert res.septic_shock_confirmed is True
    assert "SEPTIC SHOCK CONFIRMED" in res.clinical_guidance


def test_septic_shock_negative_when_lactate_normal():
    # Vasopressors without lactate > 2.0 does not meet full shock definition
    res = evaluate_septic_shock_criteria(
        sepsis_confirmed=True,
        vasopressors_required_for_map_ge_65=True,
        serum_lactate_mmol_l=1.4,
    )
    assert res.septic_shock_confirmed is False
