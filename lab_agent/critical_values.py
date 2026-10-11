from __future__ import annotations

"""Deterministic critical / urgent value rules.

Rules are evaluated independently of any language model and for EVERY supplied
test that has a configured rule (normal, abnormal, or without a reference range).

Each assessment ends in exactly one explicit ``status`` so that "not assessed"
is never confused with "not critical":

    critical            - a critical threshold/state was met
    urgent              - an urgent (but not critical) threshold/state was met
    not_critical        - a rule exists, was evaluated, and was not triggered
    no_rule_configured  - no critical-value rule exists for this test
    unit_unverified     - a rule exists but the unit is missing/unsupported, so
                          no threshold decision can be made safely
    specimen_unverified - a threshold was reached but the rule only applies to
                          specific specimen types and the specimen is unknown

These are conservative decision-support defaults. Replace them with the local
laboratory's approved critical-value policy before clinical use
(pass ``rules=`` to ``assess_criticality`` / ``LaboratoryAnalysisAgent``).
"""

from dataclasses import dataclass, field
from typing import Optional

from .knowledge import get_profile, normalize_state, to_canonical
from .schemas import NormalizedResult

SOURCE = "Project safety default; verify against local laboratory policy."


@dataclass(frozen=True)
class CriticalAssessment:
    """Risk assessment produced independently of any language model."""

    critical: bool = False
    urgent_action_required: bool = False
    severity: str | None = None
    reason: str = ""
    source: str = ""
    rule_id: str | None = None
    status: str = "no_rule_configured"


@dataclass(frozen=True)
class CriticalRule:
    rule_id: str
    test_name: str                       # canonical test name
    critical_low: float | None = None    # value <= threshold (canonical unit)
    critical_high: float | None = None   # value >= threshold
    urgent_low: float | None = None
    urgent_high: float | None = None
    critical_high_uln: float | None = None   # value >= N x lab ULN (unit independent)
    urgent_high_uln: float | None = None
    critical_states: frozenset[str] = frozenset()   # qualitative states
    urgent_states: frozenset[str] = frozenset()
    required_specimens: frozenset[str] = frozenset()  # empty -> any specimen
    low_applies_only_specimen: bool = False          # specimen only gates the *low* side
    critical_reason: str = ""
    urgent_reason: str = ""
    source: str = SOURCE


def _r(rule_id, test, **kw) -> CriticalRule:
    return CriticalRule(rule_id=rule_id, test_name=test, **kw)


_ARTERIAL = frozenset({"arterial", "arterial blood", "abg"})
_STERILE = frozenset({"blood", "csf", "cerebrospinal fluid", "sterile site", "pleural fluid", "synovial fluid",
                      "ascitic fluid", "peritoneal fluid", "bone", "tissue", "joint fluid"})

DEFAULT_CRITICAL_RULES: tuple[CriticalRule, ...] = (
    _r("glucose_crit_le40_ge500_mg_dl", "glucose", critical_low=40.0, critical_high=500.0, urgent_low=54.0,
       critical_reason="Glucose meets the configured critical threshold (<=40 or >=500 mg/dL); confirm immediately and escalate for urgent clinical assessment.",
       urgent_reason="Glucose is below 54 mg/dL (clinically significant, level-2 hypoglycemia); confirm and assess promptly."),
    _r("sodium_crit_le120_ge160_mmol_l", "sodium", critical_low=120.0, critical_high=160.0, urgent_low=125.0, urgent_high=155.0,
       critical_reason="Sodium meets the configured critical threshold (<=120 or >=160 mmol/L); confirm immediately and escalate for urgent assessment (neurologic risk; correction rate must be controlled).",
       urgent_reason="Sodium is markedly abnormal (<=125 or >=155 mmol/L); confirm and assess promptly."),
    _r("potassium_crit_le2.5_ge6.5_mmol_l", "potassium", critical_low=2.5, critical_high=6.5, urgent_low=3.0, urgent_high=6.0,
       critical_reason="Potassium meets the configured critical threshold (<=2.5 or >=6.5 mmol/L); confirm on a non-hemolyzed sample and escalate for urgent assessment/ECG.",
       urgent_reason="Potassium meets the configured potentially urgent threshold (<=3.0 or >=6.0 mmol/L); confirm and assess promptly, including possible hemolysis and ECG."),
    _r("calcium_crit_le6.5_ge13_mg_dl", "calcium", critical_low=6.5, critical_high=13.0, urgent_low=7.0, urgent_high=12.0,
       critical_reason="Calcium meets the configured critical threshold (<=6.5 or >=13.0 mg/dL); confirm (consider albumin-corrected/ionized calcium) and escalate urgently.",
       urgent_reason="Calcium is markedly abnormal (<=7.0 or >=12.0 mg/dL); confirm and assess promptly."),
    _r("magnesium_crit_le1.0_ge4.9_mg_dl", "magnesium", critical_low=1.0, critical_high=4.9,
       critical_reason="Magnesium meets the configured critical threshold (<=1.0 or >=4.9 mg/dL); confirm and escalate (arrhythmia / neuromuscular risk)."),
    _r("phosphate_crit_le1.0_mg_dl", "phosphate", critical_low=1.0, urgent_high=9.0,
       critical_reason="Phosphate is at or below the configured critical threshold of 1.0 mg/dL; confirm and escalate.",
       urgent_reason="Phosphate is at or above 9.0 mg/dL; confirm and assess renal function and calcium promptly."),
    _r("hemoglobin_crit_le7_ge20_g_dl", "hemoglobin", critical_low=7.0, critical_high=20.0, urgent_low=8.0,
       critical_reason="Hemoglobin meets the configured critical threshold (<=7.0 or >=20.0 g/dL); confirm and escalate for urgent assessment.",
       urgent_reason="Hemoglobin is below 8.0 g/dL (WHO severe-anemia range); confirm and assess promptly for bleeding, hemodynamic compromise and transfusion need."),
    _r("wbc_crit_le2_ge30_x10e9_l", "wbc", critical_low=2.0, critical_high=30.0, urgent_high=20.0,
       critical_reason="WBC meets the configured critical threshold (<=2.0 or >=30.0 x10^9/L); confirm, review smear/differential and escalate.",
       urgent_reason="WBC is >=20 x10^9/L; review smear/differential promptly."),
    _r("platelets_crit_le20_ge1000_x10e9_l", "platelets", critical_low=20.0, critical_high=1000.0, urgent_low=50.0,
       critical_reason="Platelets meet the configured critical threshold (<=20 or >=1000 x10^9/L); exclude clumping and escalate for urgent assessment (bleeding/thrombosis risk).",
       urgent_reason="Platelets are <=50 x10^9/L; exclude clumping and assess promptly for bleeding risk."),
    _r("inr_crit_ge5", "inr", critical_high=5.0, urgent_high=4.0,
       critical_reason="INR is at or above 5.0; confirm and escalate (major bleeding risk), especially if anticoagulated.",
       urgent_reason="INR is at or above 4.0; confirm and review anticoagulation/bleeding risk promptly."),
    _r("aptt_crit_ge100_s", "aptt", critical_high=100.0,
       critical_reason="aPTT is at or above 100 s; confirm, exclude heparin contamination and escalate."),
    _r("fibrinogen_crit_le100_mg_dl", "fibrinogen", critical_low=100.0,
       critical_reason="Fibrinogen is at or below 100 mg/dL; confirm and escalate (high hemorrhagic risk, evaluate for DIC)."),
    _r("creatinine_urgent_ge5_mg_dl", "creatinine", urgent_high=5.0,
       urgent_reason="Creatinine is at or above 5.0 mg/dL; confirm and assess promptly for severe kidney injury and hyperkalemia."),
    _r("troponin_urgent_gt_uln_crit_ge10x_uln", "troponin", urgent_high_uln=1.0, critical_high_uln=10.0,
       critical_reason="Troponin is >=10x the laboratory upper reference limit; treat as a possible acute myocardial injury requiring immediate clinical assessment and ECG.",
       urgent_reason="Troponin exceeds the laboratory upper reference limit; same-day ECG and serial troponin are needed to exclude acute myocardial injury."),
    _r("lactate_crit_ge4_mmol_l", "lactate", critical_high=4.0,
       critical_reason="Lactate is at or above 4.0 mmol/L; escalate urgently (hypoperfusion / sepsis assessment)."),
    _r("ph_crit_le7.20_ge7.60", "ph", critical_low=7.20, critical_high=7.60,
       critical_reason="pH meets the configured critical threshold (<=7.20 or >=7.60); confirm and escalate urgently."),
    _r("pco2_crit_le20_ge70_mmhg", "pco2", critical_low=20.0, critical_high=70.0, urgent_high=60.0,
       critical_reason="pCO2 meets the configured critical threshold (<=20 or >=70 mmHg); confirm and escalate urgently.",
       urgent_reason="pCO2 is >=60 mmHg (significant hypercapnia); confirm and assess ventilation promptly."),
    _r("po2_crit_le40_arterial", "po2", critical_low=40.0, required_specimens=_ARTERIAL, low_applies_only_specimen=True,
       critical_reason="Arterial pO2 is at or below 40 mmHg; escalate urgently (severe hypoxemia)."),
    _r("bicarbonate_crit_le10_ge40_mmol_l", "bicarbonate", critical_low=10.0, critical_high=40.0, urgent_low=15.0,
       critical_reason="Bicarbonate meets the configured critical threshold (<=10 or >=40 mmol/L); confirm, obtain blood gas and escalate.",
       urgent_reason="Bicarbonate is <=15 mmol/L (marked metabolic acidosis component); obtain blood gas, lactate, ketones and anion gap promptly."),
    _r("digoxin_crit_ge2.5_ng_ml", "digoxin level", critical_high=2.5, urgent_high=2.0,
       critical_reason="Digoxin is at or above 2.5 ng/mL; escalate urgently (toxicity risk; check potassium and ECG).",
       urgent_reason="Digoxin is at or above 2.0 ng/mL; assess for toxicity promptly (confirm timing relative to last dose)."),
    _r("ethanol_crit_ge300_mg_dl", "blood ethanol", critical_high=300.0,
       critical_reason="Blood ethanol is at or above 300 mg/dL; escalate (risk of respiratory depression / coma)."),
    _r("synovial_wbc_urgent_ge50000", "synovial fluid wbc", urgent_high=50000.0,
       urgent_reason="Synovial WBC is >=50,000 cells/uL; septic arthritis must be excluded urgently (Gram stain, culture, crystals)."),
    _r("blasts_critical_present", "peripheral smear blast cells", critical_states=frozenset({"present", "positive", "detected"}),
       critical_reason="Blast cells are reported on the peripheral smear; this is a critical hematology finding that requires immediate clinician notification and urgent hematopathology / hematology review."),
    _r("culture_critical_sterile_site_positive", "culture", critical_states=frozenset({"positive"}), required_specimens=_STERILE,
       critical_reason="A positive culture from a sterile site (blood/CSF/other sterile fluid) is a critical microbiology result; notify the clinician immediately."),
)

_RULES_BY_TEST: dict[int, dict[str, list[CriticalRule]]] = {}


def _index(rules: tuple[CriticalRule, ...]) -> dict[str, list[CriticalRule]]:
    key = id(rules)
    if key not in _RULES_BY_TEST:
        index: dict[str, list[CriticalRule]] = {}
        for rule in rules:
            index.setdefault(rule.test_name, []).append(rule)
        _RULES_BY_TEST[key] = index
    return _RULES_BY_TEST[key]


def has_rule(test_name: str, rules: tuple[CriticalRule, ...] = DEFAULT_CRITICAL_RULES) -> bool:
    return test_name in _index(rules)


def assess_criticality(result: NormalizedResult, rules: tuple[CriticalRule, ...] = DEFAULT_CRITICAL_RULES) -> CriticalAssessment:
    """Assess urgency for one result against every rule configured for its test."""
    candidates = _index(rules).get(result.test_name)
    if not candidates:
        return CriticalAssessment(status="no_rule_configured")
    specimen = (result.specimen_type or "").strip().casefold()
    best_urgent: CriticalAssessment | None = None
    unverified: CriticalAssessment | None = None
    for rule in candidates:
        # ---- categorical rules ------------------------------------------------
        if rule.critical_states or rule.urgent_states:
            state = result.result_state or ""
            if state in rule.critical_states:
                if rule.required_specimens and specimen not in rule.required_specimens:
                    unverified = CriticalAssessment(False, False, None,
                        f"Result is '{state}' but the specimen source is {'unspecified' if not specimen else repr(specimen)}; the critical rule applies only to {', '.join(sorted(rule.required_specimens)[:4])}... Confirm the specimen source before deciding on critical notification.",
                        rule.source, rule.rule_id, "specimen_unverified")
                    continue
                return CriticalAssessment(True, True, "critical", rule.critical_reason, rule.source, rule.rule_id, "critical")
            if state in rule.urgent_states:
                best_urgent = CriticalAssessment(False, True, "severe", rule.urgent_reason, rule.source, rule.rule_id, "urgent")
            continue
        # ---- numeric rules ----------------------------------------------------
        try:
            raw = float(result.normalized_value)
        except (TypeError, ValueError):
            continue
        uses_uln = rule.critical_high_uln is not None or rule.urgent_high_uln is not None
        if uses_uln:
            upper = result.upper_bound
            if upper is None or upper <= 0:
                unverified = CriticalAssessment(False, False, None, "Upper reference limit unavailable; multiple-of-ULN rule could not be applied.", rule.source, rule.rule_id, "unit_unverified")
                continue
            ratio = raw / upper
            if rule.critical_high_uln is not None and ratio >= rule.critical_high_uln:
                return CriticalAssessment(True, True, "critical", rule.critical_reason, rule.source, rule.rule_id, "critical")
            if rule.urgent_high_uln is not None and ratio > rule.urgent_high_uln:
                best_urgent = CriticalAssessment(False, True, "severe", rule.urgent_reason, rule.source, rule.rule_id, "urgent")
            continue
        profile = get_profile(result.test_name)
        value, verified = to_canonical(profile, raw, result.unit)
        if not verified:
            # Would the value breach a threshold if the canonical unit were meant?
            would = ((rule.critical_low is not None and raw <= rule.critical_low) or (rule.critical_high is not None and raw >= rule.critical_high)
                     or (rule.urgent_low is not None and raw <= rule.urgent_low) or (rule.urgent_high is not None and raw >= rule.urgent_high))
            note = (" The numeric value would reach a threshold if reported in " + (profile.unit if profile and profile.unit else "the standard unit") + "; verify the unit urgently.") if would else ""
            unverified = CriticalAssessment(False, False, None, "Unit missing or unsupported, so the critical-value rule could not be applied safely." + note, rule.source, rule.rule_id, "unit_unverified")
            continue
        low_hit = rule.critical_low is not None and value <= rule.critical_low
        high_hit = rule.critical_high is not None and value >= rule.critical_high
        if low_hit or high_hit:
            gated = rule.required_specimens and specimen not in rule.required_specimens and (low_hit or not rule.low_applies_only_specimen)
            if gated:
                unverified = CriticalAssessment(False, False, None, f"Value reached the critical threshold but the rule applies only to {', '.join(sorted(rule.required_specimens))} specimens; specimen is {'unspecified' if not specimen else repr(specimen)}. Confirm the specimen type.", rule.source, rule.rule_id, "specimen_unverified")
                continue
            return CriticalAssessment(True, True, "critical", rule.critical_reason, rule.source, rule.rule_id, "critical")
        if (rule.urgent_low is not None and value <= rule.urgent_low) or (rule.urgent_high is not None and value >= rule.urgent_high):
            best_urgent = CriticalAssessment(False, True, "severe", rule.urgent_reason, rule.source, rule.rule_id, "urgent")
    if best_urgent is not None:
        return best_urgent
    if unverified is not None:
        return unverified
    return CriticalAssessment(status="not_critical", rule_id=candidates[0].rule_id)
