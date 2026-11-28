"""
Pulmonary Embolism (PE) Integrated Clinical Decision Pathway Module.

Based on:
- 2026 AHA/ACC Multisociety Guideline for Evaluation and Management of Acute PE in Adults.
- Wells PS, et al. Derivation of a simple clinical model to categorize patients with suspected pulmonary embolism.
  Thromb Haemost. 2000;83(3):416-420.
- Kline JA, et al. Prospective multicenter evaluation of the pulmonary embolism rule-out criteria.
  J Thromb Haemost. 2008;6(5):772-780.
- van der Hulle T, et al. Simplified diagnostic management of suspected pulmonary embolism (the YEARS study).
  Lancet. 2017;390(10091):289-297.

Clinical Principles:
1. Wells pretest probability and PE severity classification are separate clinical concepts.
2. PERC is ONLY applicable when pretest probability is low.
3. Incorporates age-adjusted D-dimer and YEARS algorithm thresholds.
4. Classifies confirmed/suspected PE into 2026 AHA/ACC Clinical Categories A-E.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class WellsPEInput:
    dvt_clinical_signs: bool = False  # Signs/symptoms of DVT (+3.0)
    pe_most_likely_or_equal: bool = False  # An alternative diagnosis is less likely than PE (+3.0)
    heart_rate: float | None = None  # Heart rate > 100 bpm (+1.5)
    immobilization_or_surgery: bool = False  # Immobilization >= 3 days or surgery within 4 weeks (+1.5)
    previous_dvt_pe: bool = False  # Prior objectively diagnosed DVT or PE (+1.5)
    hemoptysis: bool = False  # Hemoptysis (+1.0)
    active_malignancy: bool = False  # Treatment ongoing, within 6 months, or palliative (+1.0)


@dataclass
class WellsPEResult:
    score: float
    two_tier_category: Literal["unlikely", "likely"]
    three_tier_category: Literal["low", "moderate", "high"]
    items_breakdown: dict[str, float] = field(default_factory=dict)
    diagnostic_strategy: str = ""
    guideline_citation: str = "Wells et al. Thromb Haemost 2000; 2026 AHA/ACC PE Guideline"


def calculate_wells_pe(inp: WellsPEInput) -> WellsPEResult:
    score = 0.0
    items: dict[str, float] = {}

    if inp.dvt_clinical_signs:
        score += 3.0
        items["dvt_clinical_signs"] = 3.0

    if inp.pe_most_likely_or_equal:
        score += 3.0
        items["pe_most_likely"] = 3.0

    if inp.heart_rate is not None and inp.heart_rate > 100:
        score += 1.5
        items["tachycardia_gt_100"] = 1.5

    if inp.immobilization_or_surgery:
        score += 1.5
        items["immobilization_or_surgery"] = 1.5

    if inp.previous_dvt_pe:
        score += 1.5
        items["previous_dvt_pe"] = 1.5

    if inp.hemoptysis:
        score += 1.0
        items["hemoptysis"] = 1.0

    if inp.active_malignancy:
        score += 1.0
        items["active_malignancy"] = 1.0

    two_tier: Literal["unlikely", "likely"] = "likely" if score > 4.0 else "unlikely"

    if score < 2.0:
        three_tier: Literal["low", "moderate", "high"] = "low"
        strategy = (
            f"Wells score: {score:.1f} (PE Unlikely / Low pretest risk). "
            "Consider PERC rule if low pretest suspicion; otherwise high-sensitivity D-dimer testing indicated."
        )
    elif score <= 6.0:
        three_tier = "moderate"
        strategy = (
            f"Wells score: {score:.1f} (Moderate pretest risk). "
            "PERC is NOT applicable. High-sensitivity D-dimer or CT Pulmonary Angiography (CTPA) indicated."
        )
    else:
        three_tier = "high"
        strategy = (
            f"Wells score: {score:.1f} (PE Likely / High pretest risk). "
            "PERC is NOT applicable. Immediate CT Pulmonary Angiography indicated; do not delay for D-dimer."
        )

    return WellsPEResult(
        score=score,
        two_tier_category=two_tier,
        three_tier_category=three_tier,
        items_breakdown=items,
        diagnostic_strategy=strategy
    )


@dataclass
class PERCInput:
    age: int
    heart_rate: float
    spo2_room_air: float
    unilateral_leg_swelling: bool = False
    hemoptysis: bool = False
    recent_surgery_or_trauma: bool = False
    prior_dvt_pe: bool = False
    hormone_or_estrogen_use: bool = False
    pretest_probability: Literal["low", "moderate", "high"] = "low"


@dataclass
class PERCResult:
    applicable: bool
    pe_ruled_out: bool
    criteria_met_count: int  # Number of low-risk criteria satisfied (out of 8)
    failed_criteria: list[str] = field(default_factory=list)
    clinical_recommendation: str = ""
    guideline_citation: str = "Kline JA et al. J Thromb Haemost 2008; 2026 AHA/ACC PE Guideline"


def evaluate_perc_rule(inp: PERCInput) -> PERCResult:
    if inp.pretest_probability in ("moderate", "high"):
        return PERCResult(
            applicable=False,
            pe_ruled_out=False,
            criteria_met_count=0,
            failed_criteria=["Pretest probability is moderate or high"],
            clinical_recommendation=(
                "PERC is NOT applicable: Guideline constraint mandates PERC only for patients with LOW "
                "clinical pretest probability. Diagnostic evaluation (D-dimer or CTPA) is mandatory."
            )
        )

    failed: list[str] = []

    if inp.age >= 50:
        failed.append(f"Age >= 50 ({inp.age} years)")
    if inp.heart_rate >= 100:
        failed.append(f"Heart rate >= 100 ({inp.heart_rate:.0f} bpm)")
    if inp.spo2_room_air < 95.0:
        failed.append(f"SpO2 < 95% on room air ({inp.spo2_room_air:.0f}%)")
    if inp.unilateral_leg_swelling:
        failed.append("Unilateral leg swelling present")
    if inp.hemoptysis:
        failed.append("Hemoptysis reported")
    if inp.recent_surgery_or_trauma:
        failed.append("Recent surgery or trauma within 4 weeks")
    if inp.prior_dvt_pe:
        failed.append("History of prior DVT or PE")
    if inp.hormone_or_estrogen_use:
        failed.append("Exogenous estrogen or oral hormone use")

    met_count = 8 - len(failed)

    if met_count == 8:
        return PERCResult(
            applicable=True,
            pe_ruled_out=True,
            criteria_met_count=8,
            failed_criteria=[],
            clinical_recommendation=(
                "PERC negative (all 8 low-risk criteria satisfied in low-pretest patient). "
                "PE can be ruled out without D-dimer or imaging (false negative rate < 1.0%)."
            )
        )
    else:
        return PERCResult(
            applicable=True,
            pe_ruled_out=False,
            criteria_met_count=met_count,
            failed_criteria=failed,
            clinical_recommendation=(
                f"PERC positive: {len(failed)} criterion(s) positive: {', '.join(failed)}. "
                "PE cannot be ruled out by PERC alone; D-dimer or imaging indicated."
            )
        )


@dataclass
class YearsResult:
    years_score: int
    items_present: list[str]
    d_dimer_threshold_ng_ml: float
    d_dimer_evaluated: bool
    pe_excluded_by_years: bool | None
    recommendation: str
    guideline_citation: str = "van der Hulle T et al. Lancet 2017 (YEARS Study)"


def evaluate_years_algorithm(
    dvt_signs: bool,
    hemoptysis: bool,
    pe_most_likely: bool,
    d_dimer_value_feu: float | None = None
) -> YearsResult:
    items = []
    if dvt_signs:
        items.append("Clinical signs of DVT")
    if hemoptysis:
        items.append("Hemoptysis")
    if pe_most_likely:
        items.append("PE most likely diagnosis")

    years_score = len(items)
    threshold = 1000.0 if years_score == 0 else 500.0

    if d_dimer_value_feu is None:
        return YearsResult(
            years_score=years_score,
            items_present=items,
            d_dimer_threshold_ng_ml=threshold,
            d_dimer_evaluated=False,
            pe_excluded_by_years=None,
            recommendation=(
                f"YEARS criteria: {years_score} item(s) present ({', '.join(items) if items else 'None'}). "
                f"Effective D-dimer threshold is {threshold:.0f} ng/mL FEU. Awaiting D-dimer measurement."
            )
        )

    excluded = d_dimer_value_feu < threshold
    if excluded:
        rec = f"D-dimer ({d_dimer_value_feu:.0f} ng/mL) is below the YEARS threshold ({threshold:.0f} ng/mL). PE safely ruled out without CTPA."
    else:
        rec = f"D-dimer ({d_dimer_value_feu:.0f} ng/mL) meets/exceeds the YEARS threshold ({threshold:.0f} ng/mL). CT Pulmonary Angiography (CTPA) indicated."

    return YearsResult(
        years_score=years_score,
        items_present=items,
        d_dimer_threshold_ng_ml=threshold,
        d_dimer_evaluated=True,
        pe_excluded_by_years=excluded,
        recommendation=rec
    )


def calculate_age_adjusted_ddimer_cutoff(age: int) -> float:
    if age <= 50:
        return 500.0
    return float(age * 10)


@dataclass
class PeSeverityCategoryResult:
    category: Literal["A", "B", "C", "D", "E"]
    title: str
    hemodynamic_status: str
    rv_dysfunction_present: bool
    biomarkers_elevated: bool
    clinical_management: str
    guideline_citation: str = "2026 AHA/ACC Acute PE Multisociety Guideline"


def classify_2026_aha_pe_category(
    systolic_bp: float,
    shock_or_arrest: bool = False,
    rv_dysfunction_echo_or_ct: bool = False,
    troponin_or_bnp_elevated: bool = False,
    spesi_score: int = 0,
    incidental_subsegmental: bool = False
) -> PeSeverityCategoryResult:
    if shock_or_arrest or systolic_bp < 90:
        return PeSeverityCategoryResult(
            category="A",
            title="Category A: Hemodynamically Unstable / Massive PE",
            hemodynamic_status="Unstable (Hypotension SBP < 90 or Obstructive Shock)",
            rv_dysfunction_present=rv_dysfunction_echo_or_ct,
            biomarkers_elevated=troponin_or_bnp_elevated,
            clinical_management=(
                "Immediate emergency resuscitation. Urgent reperfusion therapy required (systemic thrombolysis "
                "or catheter-directed embolectomy) plus full-dose parenteral anticoagulation. PERT activation."
            )
        )

    if rv_dysfunction_echo_or_ct and troponin_or_bnp_elevated:
        return PeSeverityCategoryResult(
            category="B",
            title="Category B: Submassive / Intermediate-High Risk",
            hemodynamic_status="Normotensive (SBP >= 90 mmHg)",
            rv_dysfunction_present=True,
            biomarkers_elevated=True,
            clinical_management=(
                "Hospital admission to monitored intermediate care / ICU. Immediate therapeutic anticoagulation. "
                "Close hemodynamic monitoring for secondary decompensation; rescue reperfusion backup."
            )
        )

    if rv_dysfunction_echo_or_ct or troponin_or_bnp_elevated:
        return PeSeverityCategoryResult(
            category="C",
            title="Category C: Intermediate-Low Risk",
            hemodynamic_status="Normotensive (SBP >= 90 mmHg)",
            rv_dysfunction_present=rv_dysfunction_echo_or_ct,
            biomarkers_elevated=troponin_or_bnp_elevated,
            clinical_management=(
                "Hospitalization in acute care telemetry bed. Therapeutic anticoagulation. "
                "Serial biomarker monitoring and clinical surveillance."
            )
        )

    if incidental_subsegmental:
        return PeSeverityCategoryResult(
            category="E",
            title="Category E: Incidental / Subsegmental PE",
            hemodynamic_status="Normotensive, asymptomatic or incidental",
            rv_dysfunction_present=False,
            biomarkers_elevated=False,
            clinical_management=(
                "Evaluate for lower extremity DVT and reversible risk factors. Individualize anticoagulation "
                "decision based on bleeding risk vs. recurrence risk."
            )
        )

    return PeSeverityCategoryResult(
        category="D",
        title="Category D: Low Risk PE",
        hemodynamic_status="Normotensive with no RV strain and normal biomarkers",
        rv_dysfunction_present=False,
        biomarkers_elevated=False,
        clinical_management=(
            "Standard therapeutic anticoagulation (DOAC preferred). Candidate for short stay (< 24-48 hours) "
            "or early outpatient management if social and clinical stability criteria satisfied."
        )
    )
