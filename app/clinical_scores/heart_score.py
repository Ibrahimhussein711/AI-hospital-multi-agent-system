"""
HEART Score Clinical Calculation Module for Acute Coronary Syndrome (ACS).

Based on:
- Six AJ, Backus BE, Kelder JC. Chest pain in the emergency department: value of the HEART score.
  Neth Heart J. 2008;16(6):191-196.
- Backus BE, et al. A prospective validation of the HEART score for chest pain patients at the emergency department.
  Int J Cardiol. 2013;168(3):2153-2158.
- 2025 ACC/AHA ACS Clinical Practice Guidelines.

Governance Rule:
Zero LLM calculation. All scoring is deterministic. If any component (especially ECG or Troponin)
is missing, the calculation refuses to guess or output a misleading total score.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class HeartScoreInput:
    history_score: int | None = None  # 0: slightly, 1: moderately, 2: highly suspicious
    ecg_score: int | None = None  # 0: normal, 1: non-specific repolarization, 2: significant ST-deviation
    age: int | None = None  # Age in years (<45 -> 0, 45-64 -> 1, >=65 -> 2)
    risk_factors_score: int | None = None  # 0: no risk factors, 1: 1-2 risk factors, 2: >=3 risk factors or atherosclerotic disease
    troponin_value: float | None = None  # Numeric lab value
    troponin_url: float = 0.04  # 99th percentile upper reference limit (URL) for local assay (default: 0.04 ng/mL)
    troponin_unit: str = "ng/mL"  # Unit of measurement


@dataclass
class HeartScoreResult:
    status: Literal["complete", "incomplete", "invalid"]
    total_score: int | None = None
    risk_category: Literal["low", "moderate", "high"] | None = None
    mace_risk_percentage: str | None = None
    components: dict[str, int | None] = field(default_factory=dict)
    missing_components: list[str] = field(default_factory=list)
    clinical_recommendation: str = ""
    guideline_citation: str = (
        "2025 ACC/AHA ACS Guideline; Six et al. Neth Heart J 2008 / Backus et al. Int J Cardiol 2013"
    )


def calculate_age_score(age: int) -> int:
    if age < 45:
        return 0
    elif age <= 64:
        return 1
    else:
        return 2


def calculate_troponin_score(value: float, url: float) -> int:
    if value <= url:
        return 0
    elif value <= 2.0 * url:
        return 1
    else:
        return 2


def calculate_heart_score(inp: HeartScoreInput) -> HeartScoreResult:
    missing: list[str] = []
    components: dict[str, int | None] = {}

    # 1. History
    if inp.history_score is None:
        missing.append("History")
        components["history"] = None
    elif inp.history_score in (0, 1, 2):
        components["history"] = inp.history_score
    else:
        return HeartScoreResult(
            status="invalid",
            clinical_recommendation="Invalid history score provided (must be 0, 1, or 2)."
        )

    # 2. ECG
    if inp.ecg_score is None:
        missing.append("ECG")
        components["ecg"] = None
    elif inp.ecg_score in (0, 1, 2):
        components["ecg"] = inp.ecg_score
    else:
        return HeartScoreResult(
            status="invalid",
            clinical_recommendation="Invalid ECG score provided (must be 0, 1, or 2)."
        )

    # 3. Age
    if inp.age is None:
        missing.append("Age")
        components["age"] = None
    elif inp.age < 0 or inp.age > 130:
        return HeartScoreResult(
            status="invalid",
            clinical_recommendation=f"Invalid patient age ({inp.age} years)."
        )
    else:
        components["age"] = calculate_age_score(inp.age)

    # 4. Risk Factors
    if inp.risk_factors_score is None:
        missing.append("Risk Factors")
        components["risk_factors"] = None
    elif inp.risk_factors_score in (0, 1, 2):
        components["risk_factors"] = inp.risk_factors_score
    else:
        return HeartScoreResult(
            status="invalid",
            clinical_recommendation="Invalid risk factors score (must be 0, 1, or 2)."
        )

    # 5. Troponin
    if inp.troponin_value is None:
        missing.append("Troponin")
        components["troponin"] = None
    elif inp.troponin_value < 0:
        return HeartScoreResult(
            status="invalid",
            clinical_recommendation="Troponin value cannot be negative."
        )
    else:
        if inp.troponin_url <= 0:
            return HeartScoreResult(
                status="invalid",
                clinical_recommendation="Assay upper reference limit (URL) must be positive."
            )
        components["troponin"] = calculate_troponin_score(inp.troponin_value, inp.troponin_url)

    # Incomplete Handling
    if missing:
        calculated_points = sum(v for v in components.values() if v is not None)
        return HeartScoreResult(
            status="incomplete",
            total_score=None,
            risk_category=None,
            mace_risk_percentage=None,
            components=components,
            missing_components=missing,
            clinical_recommendation=(
                f"HEART score is INCOMPLETE. Missing objective component(s): {', '.join(missing)}. "
                f"Calculated subtotal of available items: {calculated_points} points. "
                "Per 2025 ACC/AHA guidelines, do not assign a definitive risk category without complete 12-lead ECG and Troponin."
            )
        )

    # Complete Calculation
    total = sum(components.values())  # type: ignore

    if total <= 3:
        category: Literal["low", "moderate", "high"] = "low"
        mace = "0.9 - 1.7% (Low Risk of 30-day MACE)"
        recommendation = (
            "Low risk (HEART 0-3). Potential candidate for early non-invasive evaluation or outpatient discharge "
            "following clinical correlation and second negative serial biomarker."
        )
    elif total <= 6:
        category = "moderate"
        mace = "12 - 16.6% (Moderate Risk of 30-day MACE)"
        recommendation = (
            "Moderate risk (HEART 4-6). Inpatient admission or observation unit indicated. Serial cardiac troponins "
            "and further objective cardiac testing (e.g. stress testing, coronary CTA, or echo) recommended."
        )
    else:
        category = "high"
        mace = "50 - 65% (High Risk of 30-day MACE)"
        recommendation = (
            "High risk (HEART 7-10). Urgent cardiology consultation, aggressive medical therapy, and early invasive "
            "coronary angiography / cath lab activation indicated."
        )

    return HeartScoreResult(
        status="complete",
        total_score=total,
        risk_category=category,
        mace_risk_percentage=mace,
        components=components,
        missing_components=[],
        clinical_recommendation=recommendation
    )
