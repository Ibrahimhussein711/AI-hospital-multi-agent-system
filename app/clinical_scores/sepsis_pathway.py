"""
Sepsis, Severe Sepsis, and Septic Shock Clinical Scoring & Pathway Module.

Based on:
- Surviving Sepsis Campaign (SSC) International Guidelines for Management of Sepsis and Septic Shock 2026.
- Singer M, et al. The Third International Consensus Definitions for Sepsis and Septic Shock (Sepsis-3).
  JAMA. 2016;315(8):801-810.
- Seymour CW, et al. Assessment of Clinical Criteria for Sepsis: For the Third International Consensus Definitions.
  JAMA. 2016;315(8):762-774.
- Royal College of Physicians. National Early Warning Score (NEWS) 2: Standardising the assessment of acute-illness severity in the NHS. 2017.

Clinical Principles:
1. qSOFA is an adverse-outcome risk stratification tool; it is NOT diagnostic of sepsis.
2. Per 2026 SSC recommendations, qSOFA is NOT recommended as a sole screening tool.
3. Alternative validated screening tools (NEWS2, MEWS, SIRS) are implemented.
4. Sepsis-3 organ dysfunction and Septic Shock criteria are evaluated separately.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class QsofaResult:
    score: int  # 0 to 3
    is_positive: bool  # score >= 2
    is_diagnostic_of_sepsis: bool = False  # NEVER True: qSOFA is not diagnostic
    components: dict[str, int] = field(default_factory=dict)
    adverse_outcome_risk: str = ""
    clinical_warning: str = (
        "Per 2026 Surviving Sepsis Campaign (SSC) guidelines, qSOFA is NOT a diagnostic tool and is NOT "
        "recommended as a sole screening tool. A score >= 2 indicates elevated risk of in-hospital mortality / prolonged ICU stay."
    )
    guideline_citation: str = "Seymour CW et al. JAMA 2016; Surviving Sepsis Campaign 2026 Guidelines"


def calculate_qsofa(
    respiratory_rate: float | None,
    systolic_bp: float | None,
    altered_mentation_or_gcs_lt_15: bool | None
) -> QsofaResult:
    components = {}
    score = 0

    if respiratory_rate is not None:
        rr_pt = 1 if respiratory_rate >= 22.0 else 0
        components["respiratory_rate_ge_22"] = rr_pt
        score += rr_pt
    else:
        components["respiratory_rate_ge_22"] = 0

    if systolic_bp is not None:
        sbp_pt = 1 if systolic_bp <= 100.0 else 0
        components["systolic_bp_le_100"] = sbp_pt
        score += sbp_pt
    else:
        components["systolic_bp_le_100"] = 0

    if altered_mentation_or_gcs_lt_15 is not None:
        gcs_pt = 1 if altered_mentation_or_gcs_lt_15 else 0
        components["altered_mental_status"] = gcs_pt
        score += gcs_pt
    else:
        components["altered_mental_status"] = 0

    is_positive = score >= 2
    risk_desc = "High risk of in-hospital deterioration and mortality (qSOFA >= 2)" if is_positive else "Low adverse outcome risk by qSOFA (< 2)"

    return QsofaResult(
        score=score,
        is_positive=is_positive,
        is_diagnostic_of_sepsis=False,
        components=components,
        adverse_outcome_risk=risk_desc
    )


@dataclass
class SirsResult:
    score: int
    is_positive: bool  # score >= 2
    criteria_met: list[str] = field(default_factory=list)
    interpretation: str = ""
    guideline_citation: str = "Bone RC et al. Chest 1992; Surviving Sepsis Campaign 2026"


def calculate_sirs(
    temperature_c: float | None,
    heart_rate: float | None,
    respiratory_rate: float | None,
    paco2_mmhg: float | None = None,
    wbc_count: float | None = None,  # in 10^3/uL (e.g. 12.0)
    band_forms_percent: float | None = None
) -> SirsResult:
    criteria = []

    if temperature_c is not None:
        if temperature_c > 38.0 or temperature_c < 36.0:
            criteria.append(f"Temperature abnormality ({temperature_c:.1f} °C)")

    if heart_rate is not None and heart_rate > 90.0:
        criteria.append(f"Tachycardia ({heart_rate:.0f} bpm)")

    if respiratory_rate is not None and respiratory_rate > 20.0:
        criteria.append(f"Tachypnea ({respiratory_rate:.0f} bpm)")
    elif paco2_mmhg is not None and paco2_mmhg < 32.0:
        criteria.append(f"PaCO2 < 32 mmHg ({paco2_mmhg:.1f} mmHg)")

    if wbc_count is not None:
        if wbc_count > 12.0 or wbc_count < 4.0:
            criteria.append(f"WBC abnormality ({wbc_count:.1f} x10^3/uL)")
    elif band_forms_percent is not None and band_forms_percent > 10.0:
        criteria.append(f"Bandemia > 10% ({band_forms_percent:.0f}%)")

    score = len(criteria)
    positive = score >= 2

    interp = (
        f"SIRS criteria positive ({score}/4 criteria met: {', '.join(criteria)}). Screen for infection source."
        if positive else
        f"SIRS criteria negative ({score}/4 criteria met)."
    )

    return SirsResult(
        score=score,
        is_positive=positive,
        criteria_met=criteria,
        interpretation=interp
    )


@dataclass
class News2Result:
    score: int
    risk_category: Literal["low", "medium", "high"]
    clinical_response: str
    items_breakdown: dict[str, int] = field(default_factory=dict)
    guideline_citation: str = "Royal College of Physicians NEWS2 (2017/2020)"


def calculate_news2(
    respiratory_rate: float,
    spo2: float,
    on_supplemental_oxygen: bool,
    systolic_bp: float,
    pulse_rate: float,
    consciousness_not_alert: bool,  # CVPU instead of Alert
    temperature_c: float
) -> News2Result:
    score = 0
    items: dict[str, int] = {}

    # 1. Respiration Rate
    if respiratory_rate <= 8:
        rr_pt = 3
    elif respiratory_rate <= 11:
        rr_pt = 1
    elif respiratory_rate <= 20:
        rr_pt = 0
    elif respiratory_rate <= 24:
        rr_pt = 2
    else:
        rr_pt = 3
    items["respiration_rate"] = rr_pt
    score += rr_pt

    # 2. SpO2 (Scale 1 standard)
    if spo2 <= 91:
        spo2_pt = 3
    elif spo2 <= 93:
        spo2_pt = 2
    elif spo2 <= 95:
        spo2_pt = 1
    else:
        spo2_pt = 0
    items["spo2"] = spo2_pt
    score += spo2_pt

    # 3. Supplemental Oxygen
    o2_pt = 2 if on_supplemental_oxygen else 0
    items["supplemental_oxygen"] = o2_pt
    score += o2_pt

    # 4. Systolic BP
    if systolic_bp <= 90:
        sbp_pt = 3
    elif systolic_bp <= 100:
        sbp_pt = 2
    elif systolic_bp <= 110:
        sbp_pt = 1
    elif systolic_bp <= 219:
        sbp_pt = 0
    else:
        sbp_pt = 3
    items["systolic_bp"] = sbp_pt
    score += sbp_pt

    # 5. Pulse Rate
    if pulse_rate <= 40:
        hr_pt = 3
    elif pulse_rate <= 50:
        hr_pt = 1
    elif pulse_rate <= 90:
        hr_pt = 0
    elif pulse_rate <= 110:
        hr_pt = 1
    elif pulse_rate <= 130:
        hr_pt = 2
    else:
        hr_pt = 3
    items["pulse_rate"] = hr_pt
    score += hr_pt

    # 6. Consciousness (ACVPU)
    cvpu_pt = 3 if consciousness_not_alert else 0
    items["consciousness"] = cvpu_pt
    score += cvpu_pt

    # 7. Temperature
    if temperature_c <= 35.0:
        t_pt = 3
    elif temperature_c <= 36.0:
        t_pt = 1
    elif temperature_c <= 38.0:
        t_pt = 0
    elif temperature_c <= 39.0:
        t_pt = 1
    else:
        t_pt = 2
    items["temperature"] = t_pt
    score += t_pt

    # Stratification
    if score >= 7:
        cat: Literal["low", "medium", "high"] = "high"
        resp = "High clinical risk (NEWS2 >= 7). Immediate emergency review by senior clinician/critical care team."
    elif score >= 5 or any(v == 3 for v in items.values()):
        cat = "medium"
        resp = "Medium clinical risk (NEWS2 5-6 or red trigger of 3). Urgent clinical review within 1 hour."
    else:
        cat = "low"
        resp = "Low clinical risk (NEWS2 0-4). Routine ward/ED monitoring per hospital protocol."

    return News2Result(
        score=score,
        risk_category=cat,
        clinical_response=resp,
        items_breakdown=items
    )


@dataclass
class Sepsis3DiagnosisResult:
    sepsis_diagnosed: bool
    infection_suspected: bool
    acute_organ_dysfunction: bool
    dysfunction_markers: list[str] = field(default_factory=list)
    clinical_narrative: str = ""
    guideline_citation: str = "Sepsis-3 Consensus Definitions (Singer et al. JAMA 2016)"


def evaluate_sepsis3_criteria(
    suspected_or_documented_infection: bool,
    acute_sofa_increase_ge_2: bool = False,
    acute_clinical_organ_failure: bool = False,
    organ_failure_markers: list[str] | None = None
) -> Sepsis3DiagnosisResult:
    organ_markers = organ_failure_markers or []
    organ_dysfx = acute_sofa_increase_ge_2 or acute_clinical_organ_failure or len(organ_markers) > 0

    sepsis_present = suspected_or_documented_infection and organ_dysfx

    if sepsis_present:
        narrative = (
            f"SEPSIS-3 CRITERIA MET: Suspected infection accompanied by acute organ dysfunction "
            f"({', '.join(organ_markers) if organ_markers else 'acute SOFA delta >= 2'}). "
            "Requires immediate Sepsis resuscitation bundle (blood cultures, broad-spectrum IV antibiotics, lactate measurement, fluid challenge)."
        )
    elif suspected_or_documented_infection and not organ_dysfx:
        narrative = (
            "Uncomplicated infection suspected without acute organ dysfunction. Does not meet Sepsis-3 definition, "
            "but serial monitoring for clinical deterioration is required."
        )
    elif not suspected_or_documented_infection and organ_dysfx:
        narrative = (
            f"Acute organ dysfunction noted ({', '.join(organ_markers)}), but infectious etiology is not documented. "
            "Evaluate non-infectious causes of shock, hypoxia, or organ failure."
        )
    else:
        narrative = "No clinical criteria for sepsis or organ dysfunction currently identified."

    return Sepsis3DiagnosisResult(
        sepsis_diagnosed=sepsis_present,
        infection_suspected=suspected_or_documented_infection,
        acute_organ_dysfunction=organ_dysfx,
        dysfunction_markers=organ_markers,
        clinical_narrative=narrative
    )


@dataclass
class SepticShockResult:
    septic_shock_confirmed: bool
    persistent_hypotension_requiring_vasopressors: bool
    lactate_gt_2: bool
    lactate_value: float | None
    clinical_guidance: str
    guideline_citation: str = "Sepsis-3 Consensus Definitions (Singer et al. JAMA 2016); SSC 2026"


def evaluate_septic_shock_criteria(
    sepsis_confirmed: bool,
    vasopressors_required_for_map_ge_65: bool,
    serum_lactate_mmol_l: float | None,
    adequate_fluid_resuscitation_given: bool = True
) -> SepticShockResult:
    lactate_high = (serum_lactate_mmol_l is not None and serum_lactate_mmol_l > 2.0)

    # Must meet both vasopressor requirement AND hyperlactatemia despite volume
    shock_confirmed = sepsis_confirmed and vasopressors_required_for_map_ge_65 and lactate_high and adequate_fluid_resuscitation_given

    if shock_confirmed:
        guidance = (
            f"CRITICAL: SEPTIC SHOCK CONFIRMED per Sepsis-3 criteria (Persistent vasopressor requirement + "
            f"Lactate {serum_lactate_mmol_l:.1f} mmol/L despite fluid resuscitation). "
            "Immediate ICU transfer, invasive arterial line monitoring, lactate clearance protocol, and urgent source control indicated."
        )
    elif sepsis_confirmed and vasopressors_required_for_map_ge_65 and not lactate_high:
        guidance = (
            "Vasopressor-dependent hypotension in sepsis, but serum lactate is <= 2.0 mmol/L or unmeasured. "
            "High acuity cardiovascular failure; verify volume status and repeat lactate."
        )
    elif sepsis_confirmed and lactate_high and not vasopressors_required_for_map_ge_65:
        guidance = (
            f"Hyperlactatemia ({serum_lactate_mmol_l:.1f} mmol/L) in sepsis without persistent vasopressor-dependent hypotension. "
            "Severe sepsis with tissue hypoperfusion. Deliver 30 mL/kg IV crystalloids and remeasure lactate in 2-4 hours."
        )
    else:
        guidance = "Septic shock criteria not met."

    return SepticShockResult(
        septic_shock_confirmed=shock_confirmed,
        persistent_hypotension_requiring_vasopressors=vasopressors_required_for_map_ge_65,
        lactate_gt_2=lactate_high,
        lactate_value=serum_lactate_mmol_l,
        clinical_guidance=guidance
    )
