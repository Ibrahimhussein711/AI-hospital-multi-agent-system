"""
Age Boundary and Population Scope Enforcement Engine.

Clinical Governance Rule:
Do not silently merge populations. Encode scope per condition and guideline,
and flag age mismatches explicitly (e.g. NICE NG253 covers >= 16 years; 2026 AHA PE covers >= 18 years).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class AgeBoundaryCheckResult:
    is_in_scope: bool
    patient_age: int | None
    pathway: str
    guideline_id: str
    minimum_age: int
    alert_message: str = ""
    governance_directive: str = ""


def check_age_boundary(
    age: int | None,
    pathway: Literal["ACS", "PE", "Sepsis", "General"]
) -> AgeBoundaryCheckResult:
    if age is None:
        return AgeBoundaryCheckResult(
            is_in_scope=False,
            patient_age=None,
            pathway=pathway,
            guideline_id="GENERAL_AGE_POLICY",
            minimum_age=18,
            alert_message="Patient age is missing. Medora guidelines are intended exclusively for adult patients.",
            governance_directive="Request and verify patient age before applying adult clinical guidelines."
        )

    if pathway == "PE":
        # 2026 AHA/ACC PE Guideline covers adults >= 18
        if age < 18:
            return AgeBoundaryCheckResult(
                is_in_scope=False,
                patient_age=age,
                pathway="PE",
                guideline_id="PE_AHA_ACC_2026",
                minimum_age=18,
                alert_message=(
                    f"AGE MISMATCH (Age {age} < 18): The 2026 AHA/ACC Pulmonary Embolism Guideline and Wells/PERC rules "
                    "are validated strictly for adults aged 18 and over. Do NOT apply adult PE decision rules to pediatric patients."
                ),
                governance_directive="Transition case to Pediatric Emergency Medicine protocols and pediatric hematology consultation."
            )
        return AgeBoundaryCheckResult(
            is_in_scope=True,
            patient_age=age,
            pathway="PE",
            guideline_id="PE_AHA_ACC_2026",
            minimum_age=18
        )

    elif pathway == "Sepsis":
        # NICE NG253 covers >= 16, SSC 2026 covers >= 18
        if age < 16:
            return AgeBoundaryCheckResult(
                is_in_scope=False,
                patient_age=age,
                pathway="Sepsis",
                guideline_id="SEPSIS_NICE_NG253",
                minimum_age=16,
                alert_message=(
                    f"AGE MISMATCH (Age {age} < 16): NICE NG253 and Surviving Sepsis Campaign adult guidance do not cover patients under 16. "
                    "Pediatric sepsis criteria and pediatric physiological reference intervals must be utilized."
                ),
                governance_directive="Apply Pediatric Advanced Life Support (PALS) sepsis pathway immediately."
            )
        return AgeBoundaryCheckResult(
            is_in_scope=True,
            patient_age=age,
            pathway="Sepsis",
            guideline_id="SEPSIS_NICE_NG253",
            minimum_age=16
        )

    elif pathway == "ACS":
        if age < 18:
            return AgeBoundaryCheckResult(
                is_in_scope=False,
                patient_age=age,
                pathway="ACS",
                guideline_id="ACS_ACC_AHA_2025",
                minimum_age=18,
                alert_message=(
                    f"AGE MISMATCH (Age {age} < 18): Acute coronary syndrome guidelines and the HEART score are validated for adult chest pain. "
                    "Coronary artery disease is rare in pediatric populations; evaluate for myocarditis, anomalous coronary origin, or pericarditis."
                ),
                governance_directive="Refer for immediate pediatric cardiology evaluation and pediatric echocardiography."
            )
        return AgeBoundaryCheckResult(
            is_in_scope=True,
            patient_age=age,
            pathway="ACS",
            guideline_id="ACS_ACC_AHA_2025",
            minimum_age=18
        )

    return AgeBoundaryCheckResult(
        is_in_scope=True if age >= 18 else False,
        patient_age=age,
        pathway="General",
        guideline_id="ADULT_ED_CORE",
        minimum_age=18,
        alert_message=f"Patient age is {age}." if age >= 18 else f"Pediatric patient (age {age} < 18)."
    )
