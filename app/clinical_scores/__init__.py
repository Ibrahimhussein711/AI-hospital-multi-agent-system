"""
Medora Deterministic Clinical Scoring Registry.

Pure Python, mathematically verified, unit-tested clinical score modules.
Zero LLM calculation.
"""

from app.clinical_scores.heart_score import (
    HeartScoreInput,
    HeartScoreResult,
    calculate_heart_score,
)
from app.clinical_scores.pe_pathway import (
    PERCInput,
    PERCResult,
    PeSeverityCategoryResult,
    WellsPEInput,
    WellsPEResult,
    YearsResult,
    calculate_age_adjusted_ddimer_cutoff,
    calculate_wells_pe,
    classify_2026_aha_pe_category,
    evaluate_perc_rule,
    evaluate_years_algorithm,
)
from app.clinical_scores.sepsis_pathway import (
    News2Result,
    QsofaResult,
    Sepsis3DiagnosisResult,
    SepticShockResult,
    SirsResult,
    calculate_news2,
    calculate_qsofa,
    calculate_sirs,
    evaluate_sepsis3_criteria,
    evaluate_septic_shock_criteria,
)

__all__ = [
    # HEART
    "HeartScoreInput",
    "HeartScoreResult",
    "calculate_heart_score",
    # PE
    "WellsPEInput",
    "WellsPEResult",
    "calculate_wells_pe",
    "PERCInput",
    "PERCResult",
    "evaluate_perc_rule",
    "YearsResult",
    "evaluate_years_algorithm",
    "calculate_age_adjusted_ddimer_cutoff",
    "PeSeverityCategoryResult",
    "classify_2026_aha_pe_category",
    # Sepsis
    "QsofaResult",
    "calculate_qsofa",
    "SirsResult",
    "calculate_sirs",
    "News2Result",
    "calculate_news2",
    "Sepsis3DiagnosisResult",
    "evaluate_sepsis3_criteria",
    "SepticShockResult",
    "evaluate_septic_shock_criteria",
]
