"""Severity, confidence, context selection, plausibility and cross-test checks."""
from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

from .critical_values import CriticalAssessment
from .knowledge import Ctx, TestProfile, max_severity, severity_rank, to_canonical
from .schemas import Abnormality, Confidence, NormalizedResult, Severity

# --------------------------------------------------------------------------- #
# Severity
# --------------------------------------------------------------------------- #
_FOLD_LABELS = (Severity.SLIGHT, Severity.MILD, Severity.MODERATE)
GENERIC_FOLD_HIGH = (1.25, 2.0, 5.0)    # value/ULN <= a -> slight, <= b -> mild, <= c -> moderate, else severe
GENERIC_FOLD_LOW = (0.8, 0.6, 0.4)      # value/LLN >= a -> slight, >= b -> mild, >= c -> moderate, else severe


def _band(value: float, bands, high: bool) -> Severity | None:
    if not bands:
        return None
    if high:                                  # value <= threshold -> label ; beyond last -> severe
        for limit, label in bands:
            if value <= limit:
                return label
        return Severity.SEVERE
    for limit, label in bands:                # value >= threshold -> label
        if value >= limit:
            return label
    return Severity.SEVERE


def _fold(value: float, bound: float, folds, high: bool) -> Severity | None:
    if bound is None or bound <= 0:
        return None
    ratio = value / bound
    if high:
        for limit, label in zip(folds, _FOLD_LABELS):
            if ratio <= limit:
                return label
        return Severity.SEVERE
    for limit, label in zip(folds, _FOLD_LABELS):
        if ratio >= limit:
            return label
    return Severity.SEVERE


def grade_severity(result: NormalizedResult, profile: TestProfile | None, risk: CriticalAssessment,
                   implausible: bool) -> tuple[Severity, str]:
    """Return (severity, basis). ``undetermined`` is used only when grading is impossible."""
    if risk.critical:
        return Severity.CRITICAL, f"critical-value rule {risk.rule_id}"
    if result.result_type != "numeric":
        return Severity.NOT_APPLICABLE, "categorical result (no graded deviation); see action_priority"
    if implausible:
        return Severity.UNDETERMINED, "not gradable: value is physiologically implausible and must be verified before grading"
    if result.status not in (Abnormality.LOW, Abnormality.HIGH):
        return Severity.UNDETERMINED, "not gradable: no reference range"
    high = result.status == Abnormality.HIGH
    value = float(result.normalized_value)
    basis, sev = "", None
    if profile is not None and profile.unit is not None:
        canon, verified = to_canonical(profile, value, result.unit)
        if verified:
            bands = profile.bands_high if high else profile.bands_low
            sev = _band(canon, bands, high)
            if sev is not None:
                basis = f"test-specific clinical bands ({profile.unit})"
    if sev is None:
        folds = (profile.fold_high if high else profile.fold_low) if profile else None
        folds = folds or (GENERIC_FOLD_HIGH if high else GENERIC_FOLD_LOW)
        bound = result.upper_bound if high else result.lower_bound
        sev = _fold(value, bound, folds, high)
        if sev is not None:
            basis = ("test-specific fold-change from the laboratory " if (profile and (profile.fold_high if high else profile.fold_low)) else "generic fold-change from the laboratory ") + ("upper" if high else "lower") + " reference limit"
    if sev is None:
        return Severity.UNDETERMINED, "not gradable: reference limit is zero or missing and no absolute bands exist for this test"
    if profile is not None and ((not high and profile.low_nonspecific) or (high and profile.high_nonspecific)):
        if severity_rank(sev) > severity_rank(Severity.MILD):
            sev = Severity.MILD
            basis += "; capped at mild because deviations in this direction are usually clinically nonspecific"
    if risk.severity:                     # urgent rule -> at least severe
        merged = max_severity(sev, Severity(risk.severity))
        if merged != sev:
            basis = f"urgent-value rule {risk.rule_id}"
        sev = merged
    return sev, basis


def action_priority(severity: Severity, risk: CriticalAssessment, result: NormalizedResult, profile: TestProfile | None, implausible: bool) -> str:
    if risk.critical:
        return "critical"
    if risk.urgent_action_required:
        return "urgent"
    if result.result_type != "numeric":
        return profile.state_priority if profile and profile.kind == "qualitative" else "routine"
    if implausible:
        return "prompt"            # verify the specimen / entry before acting
    # Only configured urgent/critical rules escalate to "urgent"/"critical"; a severe deviation
    # without such a rule still needs prompt review.
    if severity in (Severity.SEVERE, Severity.MODERATE):
        return "prompt"
    return "routine"


# --------------------------------------------------------------------------- #
# Context selection
# --------------------------------------------------------------------------- #
def context_text(patient_context: Any) -> str:
    if isinstance(patient_context, Mapping):
        return " ".join(f"{k} {v}" for k, v in patient_context.items()).casefold()
    return str(patient_context or "").casefold()


def select_context(profile: TestProfile | None, status: Abnormality, patient_context: Any, state: str | None = None) -> tuple[list[str], list[str]]:
    """Return (missing context labels, material labels). Only items relevant to the
    test AND to the observed direction are requested, and only if not already supplied."""
    if profile is None:
        return [], []
    text = context_text(patient_context)
    direction = "high" if status in (Abnormality.HIGH, Abnormality.ABNORMAL) else "low" if status == Abnormality.LOW else None
    if direction is None:
        return [], []
    missing, material = [], []
    for item in profile.context:
        if item.when not in ("both", direction):
            continue
        if any(term in text for term in item.terms):
            continue
        missing.append(item.label)
        if item.material:
            material.append(item.label)
    return missing, material


# --------------------------------------------------------------------------- #
# Plausibility
# --------------------------------------------------------------------------- #
def plausibility_flag(result: NormalizedResult, profile: TestProfile | None) -> str | None:
    if profile is None or result.result_type != "numeric":
        return None
    try:
        raw = float(result.normalized_value)
    except (TypeError, ValueError):
        return None
    canon, verified = to_canonical(profile, raw, result.unit)
    lo, hi = profile.plausible
    if not verified:
        canon = raw       # best effort: assume canonical unit for the plausibility screen only
    if lo is not None and canon < lo:
        return f"implausible_value: {raw:g} {result.unit or ''} is below the physiologic limit (~{lo:g} {profile.unit or ''}); possible entry error, unit error, analyzer failure or undetectable-assay placeholder - verify before interpreting".replace("  ", " ")
    if hi is not None and canon > hi:
        return f"implausible_value: {raw:g} {result.unit or ''} is above the physiologic limit (~{hi:g} {profile.unit or ''}); possible entry error, unit error or analyzer failure - verify before interpreting".replace("  ", " ")
    return None


# --------------------------------------------------------------------------- #
# Confidence calibration
# --------------------------------------------------------------------------- #
def calibrate_confidence(result: NormalizedResult, profile: TestProfile | None, *, unit_ok: bool, implausible: bool,
                         flags: list[str], material_missing: list[str], expected_from_default: bool) -> tuple[Confidence, list[str]]:
    """Confidence in the *interpretation* of the finding (not disease probability).

    Components: test identification (0-1), reference quality (0-1), interpretive
    specificity of the analyte (0-2), minus penalties for missing material context
    and unresolved data-quality concerns. Implausible / inconsistent values cap at LOW.
    """
    why: list[str] = []
    score = 0
    if profile is not None:
        score += 1
        why.append("test recognized in the clinical knowledge base")
    else:
        why.append("test not in the knowledge base (generic handling only)")
    numeric = result.result_type == "numeric"
    if numeric:
        if unit_ok:
            why.append("unit verified")
        else:
            score -= 1
            why.append("unit missing/unsupported")
    ref_ok = result.reference_range_source == "laboratory supplied" and result.status in (Abnormality.LOW, Abnormality.HIGH, Abnormality.ABNORMAL, Abnormality.NORMAL)
    if ref_ok and not expected_from_default:
        score += 1
        why.append("laboratory-supplied reference")
    elif expected_from_default:
        why.append("expected state taken from catalog default, not the laboratory")
    else:
        why.append("reference quality limited")
    spec = profile.specificity if profile else 0
    score += spec
    why.append({0: "analyte is a nonspecific marker", 1: "analyte has several common causes", 2: "analyte has a well-defined clinical meaning"}[spec])
    if material_missing:
        score -= 1
        why.append("material context missing: " + ", ".join(material_missing[:3]))
    if implausible or any(f.startswith(("implausible", "inconsistent", "discordant")) for f in flags):
        why.append("data-quality concern: value must be verified (confidence capped at low)")
        return Confidence.LOW, why
    level = Confidence.HIGH if score >= 4 else Confidence.MODERATE if score >= 2 else Confidence.LOW
    if level == Confidence.HIGH and result.result_type != "numeric":
        level = Confidence.MODERATE
        why.append("categorical result: assay/specimen detail limits certainty")
    return level, why
