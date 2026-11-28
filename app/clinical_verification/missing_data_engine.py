"""
Pathway-Conditional Missing Clinical Data Detection Engine.

Clinical Governance Rule:
Missing data requirements are strictly conditional on the suspected emergency pathway.
Never demand universal mandatory tests (e.g. D-dimer is pathway-critical for suspected PE,
but must NOT be flagged as missing for an isolated STEMI or non-dyspneic patient).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class MissingDataItem:
    parameter: str
    clinical_rationale: str
    urgency_impact: Literal["critical", "high", "moderate", "advisory"]
    pathway: Literal["ACS", "PE", "Sepsis", "General"]


@dataclass
class MissingDataAnalysisResult:
    suspected_pathways: list[str]
    missing_items: list[MissingDataItem] = field(default_factory=list)
    has_critical_missing: bool = False
    clinical_guidance: str = ""


def evaluate_missing_pathway_data(
    symptoms: list[str],
    vitals: dict[str, float | str | None],
    labs: list[dict[str, str | float]],
    has_imaging: bool = False,
    history: str | None = None
) -> MissingDataAnalysisResult:
    sym_lower = " ".join(symptoms).lower() + " " + (history or "").lower()
    lab_names = [str(l.get("test", "")).lower() for l in labs]

    # Detect suspected pathways from clinical presentation
    pathways: list[str] = []
    if any(k in sym_lower for k in ["chest pain", "angina", "substernal", "myocardial", "infarction", "arm radiation", "jaw radiation"]):
        pathways.append("ACS")
    if any(k in sym_lower for k in ["dyspnea", "shortness of breath", "pleuritic", "calf pain", "leg swelling", "pulmonary embolism", "dvt"]):
        pathways.append("PE")
    if any(k in sym_lower for k in ["fever", "chills", "confusion", "altered mental", "sepsis", "flank pain", "lethargy", "hypotension"]):
        pathways.append("Sepsis")

    if not pathways:
        pathways.append("General")

    missing: list[MissingDataItem] = []

    # 1. ACS Missing Data
    if "ACS" in pathways:
        has_troponin = any("troponin" in name for name in lab_names)
        if not has_troponin:
            missing.append(MissingDataItem(
                parameter="Cardiac Troponin (hs-cTnI or conventional cTnI/cTnT)",
                clinical_rationale="Essential for NSTEMI rule-out/rule-in and HEART score risk stratification per 2025 ACC/AHA guidelines.",
                urgency_impact="critical",
                pathway="ACS"
            ))

        # Check for ECG
        missing.append(MissingDataItem(
            parameter="12-Lead Electrocardiogram (ECG)",
            clinical_rationale="Mandatory within 10 minutes of arrival to rule out ST-segment elevation myocardial infarction (STEMI).",
            urgency_impact="critical",
            pathway="ACS"
        ))

    # 2. PE Missing Data
    if "PE" in pathways:
        has_ddimer = any("d-dimer" in name or "ddimer" in name for name in lab_names)
        has_spo2 = vitals.get("spo2") is not None

        if not has_spo2:
            missing.append(MissingDataItem(
                parameter="Oxygen Saturation (SpO2)",
                clinical_rationale="Mandatory for PERC rule assessment and hypoxia severity grading in suspected pulmonary embolism.",
                urgency_impact="critical",
                pathway="PE"
            ))

        if not has_ddimer and not has_imaging:
            missing.append(MissingDataItem(
                parameter="High-Sensitivity D-Dimer (or CTPA imaging)",
                clinical_rationale="Necessary for objective exclusion of PE in low-to-moderate pretest probability patients (YEARS / Wells pathway).",
                urgency_impact="high",
                pathway="PE"
            ))

    # 3. Sepsis Missing Data
    if "Sepsis" in pathways:
        has_lactate = any("lactate" in name for name in lab_names)
        has_sbp = False
        bp_raw = vitals.get("bp")
        if bp_raw:
            has_sbp = True

        if not has_lactate:
            missing.append(MissingDataItem(
                parameter="Serum Lactate",
                clinical_rationale="Mandatory per 2026 Surviving Sepsis Campaign bundle to assess tissue hypoperfusion and occult septic shock.",
                urgency_impact="critical",
                pathway="Sepsis"
            ))

        if not has_sbp:
            missing.append(MissingDataItem(
                parameter="Blood Pressure (Systolic and Diastolic)",
                clinical_rationale="Critical for qSOFA evaluation, mean arterial pressure (MAP) calculation, and septic shock recognition.",
                urgency_impact="critical",
                pathway="Sepsis"
            ))

    has_crit = any(m.urgency_impact == "critical" for m in missing)
    guidance = (
        f"{len(missing)} essential diagnostic parameter(s) missing for suspected pathway(s) [{', '.join(pathways)}]. "
        "Do NOT fabricate these values; prompt clinician to order priority missing tests."
        if missing else
        f"All core diagnostic parameters available for suspected pathway(s) [{', '.join(pathways)}]."
    )

    return MissingDataAnalysisResult(
        suspected_pathways=pathways,
        missing_items=missing,
        has_critical_missing=has_crit,
        clinical_guidance=guidance
    )
