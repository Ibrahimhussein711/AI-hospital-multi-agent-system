"""
Clinical Discordance and Contradiction Detection Engine.

Clinical Governance Rule:
Distinguish true contradictions (mutually exclusive clinical facts) from
clinical discordance (pathophysiological phenomena that seem discordant on the surface
but are characteristic of specific disease states).

Example:
A normal chest X-ray in a severely hypoxic, tachypneic patient is classic for acute
Pulmonary Embolism (vascular occlusion without alveolar consolidation). The engine must NOT
flag this as contradicting suspected PE.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class DiscordanceItem:
    item_type: Literal["clinical_discordance", "factual_contradiction", "missing_evidence"]
    finding_a: str
    finding_b: str
    clinical_explanation: str
    diagnostic_resolution: str
    is_true_contradiction: bool


@dataclass
class DiscordanceAnalysisResult:
    has_true_contradictions: bool
    items: list[DiscordanceItem] = field(default_factory=list)
    summary_message: str = ""


def analyze_clinical_discordance(
    symptoms: list[str],
    vitals: dict[str, float | str | None],
    labs: list[dict[str, str | float]],
    imaging_impression: str | None = None,
    imaging_modality: str | None = None,
    duration_minutes: float | None = None,
    suspected_pathways: list[str] | None = None
) -> DiscordanceAnalysisResult:
    items: list[DiscordanceItem] = []
    pathways = [p.upper() for p in (suspected_pathways or [])]

    # Convert symptoms to lowercase for matching
    sym_lower = [s.lower() for s in symptoms]
    has_hypoxia = False
    spo2 = vitals.get("spo2")
    if spo2 is not None:
        try:
            has_hypoxia = float(spo2) < 94.0
        except (ValueError, TypeError):
            pass

    has_chest_pain = any("chest pain" in s or "chest discomfort" in s or "substernal" in s for s in sym_lower)
    has_dyspnea = any("dyspnea" in s or "shortness of breath" in s or "sob" in s for s in sym_lower)
    has_tachycardia = False
    hr = vitals.get("hr")
    if hr is not None:
        try:
            has_tachycardia = float(hr) > 100.0
        except (ValueError, TypeError):
            pass

    # 1. Normal CXR in Acute Hypoxic Dyspnea / Suspected PE
    if (has_hypoxia or has_dyspnea) and imaging_impression:
        imp_lower = imaging_impression.lower()
        is_normal_cxr = any(phrase in imp_lower for phrase in ["normal", "clear lungs", "no acute cardiopulmonary", "unremarkable"])
        is_cxr = imaging_modality in ("chest_xray", "cxr", "xray", None)

        if is_normal_cxr and is_cxr:
            items.append(DiscordanceItem(
                item_type="clinical_discordance",
                finding_a=f"Severe respiratory symptoms / hypoxia (SpO2: {spo2}%, Dyspnea: {has_dyspnea})",
                finding_b=f"Normal/clear chest radiograph: '{imaging_impression}'",
                clinical_explanation=(
                    "Normal chest radiography in acute hypoxia/dyspnea is a recognized hallmark of acute Pulmonary Embolism "
                    "(parenchymal architecture remains intact initially despite severe pulmonary vascular occlusion and ventilation-perfusion mismatch). "
                    "This finding does NOT contradict PE."
                ),
                diagnostic_resolution="Proceed with diagnostic evaluation for PE (CT Pulmonary Angiography or D-dimer per Wells probability).",
                is_true_contradiction=False
            ))

    # 2. Hyperacute ACS with Initial Normal Troponin
    troponin_normal = False
    for lab in labs:
        test_name = str(lab.get("test", "")).lower()
        if "troponin" in test_name:
            try:
                val = float(lab.get("value", 0))
                if val <= 0.04:  # within normal URL
                    troponin_normal = True
            except (ValueError, TypeError):
                pass

    if has_chest_pain and troponin_normal:
        is_hyperacute = duration_minutes is not None and duration_minutes < 120
        timing_str = f"{duration_minutes:.0f} min from onset" if duration_minutes else "early presentation"
        items.append(DiscordanceItem(
            item_type="clinical_discordance",
            finding_a=f"Acute retrosternal chest pain ({timing_str})",
            finding_b="Initial cardiac troponin within normal reference range",
            clinical_explanation=(
                "Initial cardiac troponin drawn < 2-3 hours from symptom onset has a known sensitivity deficit. "
                "Normal initial biomarker does not contradict Acute Coronary Syndrome (requires serial sampling at 1h or 2h)."
            ),
            diagnostic_resolution="Obtain immediate 12-lead ECG and repeat troponin at 1 to 2 hours per 2025 ACC/AHA protocol.",
            is_true_contradiction=False
        ))

    # 3. High Risk Clinical Presentation with Low Vital Signs Urgency
    sbp_val = None
    bp_raw = vitals.get("bp")
    if bp_raw and "/" in str(bp_raw):
        try:
            sbp_val = float(str(bp_raw).split("/")[0])
        except (ValueError, TypeError):
            pass

    if sbp_val and sbp_val < 90.0 and any("alert and energetic" in s for s in sym_lower):
        items.append(DiscordanceItem(
            item_type="factual_contradiction",
            finding_a=f"Profound hypotension (Systolic BP: {sbp_val} mmHg)",
            finding_b="Patient described as completely alert, energetic, and active",
            clinical_explanation="True factual or documentation contradiction between documented clinical status and vital signs.",
            diagnostic_resolution="Recheck blood pressure manually using appropriate cuff size and confirm clinical mental status.",
            is_true_contradiction=True
        ))

    has_true = any(item.is_true_contradiction for item in items)
    summary = (
        f"{len(items)} clinical divergence(s) identified ({'factual contradictions present' if has_true else 'all represent expected physiological discordances'})."
        if items else "No significant clinical discordances detected across input modalities."
    )

    return DiscordanceAnalysisResult(
        has_true_contradictions=has_true,
        items=items,
        summary_message=summary
    )
