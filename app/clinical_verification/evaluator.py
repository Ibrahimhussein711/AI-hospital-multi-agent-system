"""Comprehensive Clinical Pathway Evaluator.

Coordinates deterministic scoring, age boundary verification, discordance detection,
and pathway-conditional missing data analysis across all emergency patient cases.
Strictly adheres to:
- 2026 Surviving Sepsis Campaign / Sepsis-3 (qSOFA != diagnostic definition)
- 2026 AHA/ACC Pulmonary Embolism Guidelines & Clinical Categories A-E
- 2025 ACC/AHA ACS Guidelines & 5-component HEART Score (no LLM estimation of missing data)
"""

from __future__ import annotations

import re
from dataclasses import asdict
from typing import Any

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
from app.clinical_verification.age_boundary_checker import (
    check_age_boundary,
)
from app.clinical_verification.discordance_detector import (
    analyze_clinical_discordance,
)
from app.clinical_verification.missing_data_engine import (
    evaluate_missing_pathway_data,
)


INFECTION_TERMS = (
    "fever", "febrile", "chills", "rigors", "infection", "infected", "sepsis", "septic",
    "pneumonia", "cellulitis", "abscess", "dysuria", "uti", "pyelonephritis",
    "productive cough", "meningitis", "purulent",
)
PE_CONFIRMATION_TERMS = (
    "filling defect", "ctpa positive", "positive ctpa", "confirmed pe",
    "confirmed pulmonary embolism", "pe confirmed", "pulmonary embolism confirmed",
)


def _has_term(text: str, *terms: str) -> bool:
    """Whole-word / whole-phrase match.

    Plain substring checks produced false positives on short clinical
    abbreviations, e.g. "pe" inside "hypertension" awarded +3 Wells points
    ("PE most likely diagnosis") to every hypertensive patient.
    """
    return any(re.search(rf"\b{re.escape(t)}\b", text) for t in terms)


def run_clinical_pathway_evaluation(
    patient_data: dict[str, Any],
    triage_result: dict[str, Any] | None = None,
    lab_result: dict[str, Any] | None = None,
    radiology_result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Runs all deterministic score calculations and clinical safety verifications."""
    age = patient_data.get("age")
    symptoms = patient_data.get("symptoms", []) or []
    history = patient_data.get("medical_history", []) or []
    sym_text = " ".join(symptoms).lower() + " " + " ".join(history).lower()

    # Vitals extraction
    vitals = patient_data.get("vital_signs") or {}
    hr = vitals.get("heart_rate")
    rr = vitals.get("respiratory_rate")
    spo2 = vitals.get("oxygen_saturation")
    temp = vitals.get("temperature")
    bp = vitals.get("blood_pressure")
    sbp: float | None = None
    dbp: float | None = None
    if bp and "/" in str(bp):
        try:
            parts = str(bp).split("/")
            sbp = float(parts[0].strip())
            dbp = float(parts[1].strip())
        except (ValueError, IndexError):
            pass

    # Labs extraction
    raw_labs = patient_data.get("lab_results", []) or []
    lab_map: dict[str, float] = {}
    troponin_val: float | None = None
    troponin_assay: str | None = None
    ddimer_val: float | None = None
    lactate_val: float | None = None
    wbc_val: float | None = None
    creatinine_val: float | None = None
    platelets_val: float | None = None
    bilirubin_val: float | None = None

    for lab in raw_labs:
        tname = str(lab.get("test", "")).lower()
        tval = lab.get("value")
        if tval is not None:
            try:
                num = float(tval)
                lab_map[tname] = num
                if "troponin" in tname:
                    troponin_val = num
                    troponin_assay = lab.get("unit") or "standard"
                elif "d-dimer" in tname or "ddimer" in tname:
                    ddimer_val = num
                elif "lactate" in tname:
                    lactate_val = num
                elif "wbc" in tname or "white blood" in tname:
                    wbc_val = num
                elif "creatinine" in tname:
                    creatinine_val = num
                elif "platelet" in tname:
                    platelets_val = num
                elif "bilirubin" in tname:
                    bilirubin_val = num
            except (ValueError, TypeError):
                pass

    # Radiology extraction
    rad_data = (radiology_result or {}).get("data") or {}
    raw_findings = rad_data.get("findings")
    if isinstance(raw_findings, list):
        findings_str = " ".join(str(x) for x in raw_findings)
    else:
        findings_str = str(raw_findings or "")
    impression_str = str(rad_data.get("impression") or "")
    rad_findings = f"{findings_str} {impression_str}".strip()
    rad_modality = patient_data.get("imaging_modality")

    # Detect suspected pathways
    is_acs = any(k in sym_text for k in ["chest pain", "angina", "substernal", "myocardial", "infarction", "arm radiation", "jaw radiation", "troponin"])
    is_pe = any(k in sym_text for k in ["dyspnea", "shortness of breath", "pleuritic", "pulmonary embolism", "dvt", "calf pain", "leg swelling", "hemoptysis"])
    is_sepsis = any(k in sym_text for k in ["fever", "chills", "sepsis", "septic", "infection", "hypotension", "lethargy", "altered mental"])

    scores: dict[str, Any] = {}

    # 1. ACS Pathway Scoring (HEART Score)
    if is_acs:
        ecg_text = patient_data.get("free_text_notes", "") or ""
        history_pts = 2 if any(k in sym_text for k in ["crushing", "diaphoresis", "sweating", "radiation", "radiating"]) else (1 if "chest pain" in sym_text else 0)
        ecg_pts = 2 if "st elevation" in ecg_text.lower() or "st depression" in ecg_text.lower() else (1 if "t-wave" in ecg_text.lower() or "repolarization" in ecg_text.lower() else 0)
        risk_factors_count = sum(1 for rf in ["hypertension", "diabetes", "smoking", "hyperlipidemia", "family history", "obesity"] if rf in sym_text)
        risk_pts = 2 if (risk_factors_count >= 3 or _has_term(sym_text, "cad", "coronary artery disease") or "stent" in sym_text) else (1 if (1 <= risk_factors_count <= 2) else 0)

        heart_in = HeartScoreInput(
            history_score=history_pts,
            ecg_score=ecg_pts,
            age=age,
            risk_factors_score=risk_pts,
            troponin_value=troponin_val,
            troponin_url=0.014 if "hs" in (troponin_assay or "").lower() else 0.04,
            troponin_unit=troponin_assay or "ng/mL",
        )
        scores["heart_score"] = asdict(calculate_heart_score(heart_in))

    # 2. PE Pathway Scoring (Wells, PERC, YEARS, Age-Adjusted D-Dimer, 2026 AHA Categories)
    if is_pe:
        pe_named = _has_term(sym_text, "pe", "pulmonary embolism", "embolism")
        wells_in = WellsPEInput(
            dvt_clinical_signs="dvt" in sym_text or "calf pain" in sym_text or "leg swelling" in sym_text,
            pe_most_likely_or_equal=pe_named,
            heart_rate=hr,
            immobilization_or_surgery="surgery" in sym_text or "immobil" in sym_text or "bed rest" in sym_text,
            previous_dvt_pe="history of pe" in sym_text or "history of dvt" in sym_text or "prior pe" in sym_text,
            hemoptysis="hemoptysis" in sym_text or "coughing blood" in sym_text,
            active_malignancy="cancer" in sym_text or "malignan" in sym_text or "chemo" in sym_text,
        )
        wells_res = calculate_wells_pe(wells_in)
        scores["wells_pe"] = asdict(wells_res)

        # PERC Rule (evaluated with patient's three-tier pretest probability)
        perc_in = PERCInput(
            age=age or 0,
            heart_rate=hr or 70.0,
            spo2_room_air=spo2 or 98.0,
            unilateral_leg_swelling="swelling" in sym_text or "calf" in sym_text,
            hemoptysis="hemoptysis" in sym_text,
            recent_surgery_or_trauma="surgery" in sym_text or "trauma" in sym_text,
            prior_dvt_pe="history of pe" in sym_text or "prior dvt" in sym_text,
            hormone_or_estrogen_use="estrogen" in sym_text or "oral contraceptive" in sym_text or _has_term(sym_text, "hrt", "ocp"),
            pretest_probability=wells_res.three_tier_category,
        )
        perc_res = evaluate_perc_rule(perc_in)
        scores["perc_rule"] = asdict(perc_res)

        # YEARS Algorithm
        years_res = evaluate_years_algorithm(
            dvt_signs="dvt" in sym_text or "calf" in sym_text,
            hemoptysis="hemoptysis" in sym_text,
            pe_most_likely=pe_named,
            d_dimer_value_feu=ddimer_val,
        )
        scores["years_algorithm"] = asdict(years_res)

        # Age-Adjusted D-Dimer Cutoff
        if age:
            scores["age_adjusted_ddimer_cutoff_ng_ml"] = calculate_age_adjusted_ddimer_cutoff(age)

        # 2026 AHA/ACC PE Clinical Category
        is_instability = (sbp is not None and sbp < 90) or "hypotension" in sym_text or "shock" in sym_text
        has_rv_strain = "rv strain" in rad_findings.lower() or "right ventricular" in rad_findings.lower()
        has_pos_biomarker = (troponin_val is not None and troponin_val > 0.04) or (ddimer_val is not None and ddimer_val > 500)
        pe_cat = classify_2026_aha_pe_category(
            systolic_bp=sbp or 120.0,
            shock_or_arrest=is_instability,
            rv_dysfunction_echo_or_ct=has_rv_strain,
            troponin_or_bnp_elevated=has_pos_biomarker,
        )
        pe_category = asdict(pe_cat)
        # AHA/ACC severity categories (and their anticoagulation/reperfusion
        # management) apply to CONFIRMED acute PE. When PE is only suspected
        # (e.g. dyspnea in an obvious ACS presentation) the category must be
        # shown as provisional, not as a treatment instruction.
        confirm_text = f"{sym_text} {(patient_data.get('free_text_notes') or '').lower()} {str(rad_findings).lower()}"
        pe_confirmed = _has_term(confirm_text, *PE_CONFIRMATION_TERMS)
        pe_category["pe_confirmed"] = pe_confirmed
        if not pe_confirmed:
            pe_category["title"] = f"{pe_category['title']} (provisional: applies only if acute PE is confirmed)"
            pe_category["clinical_management"] = (
                "PE is suspected, not confirmed. Complete the diagnostic pathway first "
                "(Wells/PERC/YEARS, D-dimer or CTPA). If acute PE is confirmed: "
                + pe_category["clinical_management"]
            )
        scores["aha_2026_pe_category"] = pe_category

    # 3. Sepsis Pathway Scoring (qSOFA, SIRS, NEWS2, Sepsis-3, Septic Shock)
    if is_sepsis or temp is not None:
        qsofa_res = calculate_qsofa(
            respiratory_rate=rr,
            systolic_bp=sbp,
            altered_mentation_or_gcs_lt_15="altered" in sym_text or "confusion" in sym_text or "letharg" in sym_text,
        )
        scores["qsofa"] = asdict(qsofa_res)

        sirs_res = calculate_sirs(
            temperature_c=temp,
            heart_rate=hr,
            respiratory_rate=rr,
            wbc_count=wbc_val,
        )
        scores["sirs"] = asdict(sirs_res)

        if all(v is not None for v in (rr, spo2, sbp, hr, temp)):
            news_res = calculate_news2(
                respiratory_rate=rr,
                spo2=spo2,
                on_supplemental_oxygen="oxygen" in sym_text,
                systolic_bp=sbp,
                pulse_rate=hr,
                consciousness_not_alert=("confusion" in sym_text or "altered" in sym_text),
                temperature_c=temp,
            )
            scores["news2"] = asdict(news_res)

        # Infection must be supported by actual signs, not assumed because a
        # temperature was recorded (previously hard-coded to True, so every
        # patient with vitals was labelled "infection suspected").
        abnormal_temp = temp is not None and (temp >= 38.0 or temp < 36.0)
        abnormal_wbc = wbc_val is not None and (wbc_val > 12.0 or wbc_val < 4.0)
        infection_suspected = _has_term(sym_text, *INFECTION_TERMS) or abnormal_temp or abnormal_wbc
        sepsis3_res = evaluate_sepsis3_criteria(
            suspected_or_documented_infection=infection_suspected,
            acute_sofa_increase_ge_2=(lactate_val is not None and lactate_val >= 2.0) or (sbp is not None and sbp < 90),
            acute_clinical_organ_failure=(lactate_val is not None and lactate_val >= 2.0),
            organ_failure_markers=[f"Lactate {lactate_val} mmol/L"] if lactate_val else [],
        )
        scores["sepsis_3"] = asdict(sepsis3_res)

        shock_res = evaluate_septic_shock_criteria(
            sepsis_confirmed=sepsis3_res.sepsis_diagnosed,
            vasopressors_required_for_map_ge_65="vasopressor" in sym_text or "norepinephrine" in sym_text,
            serum_lactate_mmol_l=lactate_val,
            adequate_fluid_resuscitation_given="fluids" in sym_text or "bolus" in sym_text or "resuscitation" in sym_text,
        )
        scores["septic_shock"] = asdict(shock_res)

    # 4. Age Boundary Enforcement
    primary_pathway = "PE" if is_pe else ("ACS" if is_acs else ("Sepsis" if is_sepsis else "General"))
    age_check = check_age_boundary(age, primary_pathway)

    # 5. Discordance & Contradiction Detection
    pathways_list = []
    if is_acs:
        pathways_list.append("ACS")
    if is_pe:
        pathways_list.append("PE")
    if is_sepsis:
        pathways_list.append("Sepsis")

    discordance_res = analyze_clinical_discordance(
        symptoms=symptoms,
        vitals={"hr": hr, "spo2": spo2, "bp": bp},
        labs=raw_labs,
        imaging_impression=rad_findings if rad_findings else None,
        imaging_modality=rad_modality,
        suspected_pathways=pathways_list,
    )

    # 6. Pathway-Conditional Missing Data Analysis
    missing_data_res = evaluate_missing_pathway_data(
        symptoms=symptoms,
        vitals={"hr": hr, "spo2": spo2, "bp": bp},
        labs=raw_labs,
        has_imaging=bool(rad_findings or patient_data.get("has_imaging")),
        history=" ".join(history),
    )

    return {
        "deterministic_scores": scores,
        "age_boundary_check": asdict(age_check),
        "discordance_analysis": asdict(discordance_res),
        "missing_pathway_data": asdict(missing_data_res),
        "suspected_pathways": pathways_list,
    }
