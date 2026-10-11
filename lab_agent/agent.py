from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from datetime import datetime, timezone
from time import monotonic
from typing import Any

from .catalog import canonical_test_name
from .critical_values import CriticalAssessment, CriticalRule, DEFAULT_CRITICAL_RULES, assess_criticality, has_rule
from .grading import action_priority, calibrate_confidence, grade_severity, plausibility_flag, select_context
from .interpreter import (FallbackInterpreter, InterpretationError, OllamaInterpreter, StructuredFinding,
                          StructuredInterpretation, parse_structured_response)
from .knowledge import TestProfile, get_profile, normalize_state, to_canonical
from .observability import AnalysisTrace, ModelStatus
from .parser import LabInputError, normalize_test_name, parse_lab_input
from .patterns import cross_checks, detect_patterns
from .ranges import classify, parse_reference_range
from .reference_data import ReferenceDataResolver
from .schemas import (AbnormalValue, Abnormality, ClinicalPattern, Confidence, CriticalAuditEntry, InformationalResult,
                      LabInput, LabOutput, NormalizedResult, Severity, UnknownResult)

_ABNORMAL = {Abnormality.LOW, Abnormality.HIGH, Abnormality.ABNORMAL}
_POSITIVE_STATES = {"positive", "detected", "present", "resistant", "intermediate", "reactive"}
NOT_A_DIAGNOSIS = "Clinical correlation is required; this is not a confirmed diagnosis."


# --------------------------------------------------------------------------- #
# Model-output mapping helpers (the model only supplies optional commentary)
# --------------------------------------------------------------------------- #
def _test_tokens(name: str) -> set[str]:
    tokens = {part for part in normalize_test_name(name).split() if len(part) > 1}
    joined = "".join(tokens)
    if joined:
        tokens.add(joined)
    return tokens


def _significance_is_mappable(text: str, result: NormalizedResult) -> bool:
    lowered = text.casefold()
    tokens = _test_tokens(result.test_name)
    aliases = {"wbc": {"wbc", "white blood cell", "leukocyt", "leukopenia", "leukocytosis"}, "platelet": {"platelet", "thrombocyt"},
               "hemoglobin": {"hemoglobin", "haemoglobin", "hb", "anemia", "anaemia"}}
    for token in list(tokens):
        key = token.rstrip("s")
        if key in aliases:
            tokens.update(aliases[key])
    return any(token in lowered for token in tokens)


def _canonical_model_test_name(name: str) -> str:
    return canonical_test_name(name)


def _map_named_model_findings(findings: list[StructuredFinding], expected: list[NormalizedResult]) -> list[StructuredFinding | None]:
    """Map named findings; unknown, ambiguous and duplicate entries are ignored (never assigned by position)."""
    expected_names = [r.test_name for r in expected]
    by_canonical = {_canonical_model_test_name(n): n for n in expected_names}
    mapped: dict[str, StructuredFinding] = {}
    for item in findings:
        target = by_canonical.get(_canonical_model_test_name(item.test_name))
        if target is None:
            evidence = " ".join(filter(None, (item.test_name, item.finding, item.significance)))
            candidates = [r.test_name for r in expected if _significance_is_mappable(evidence, r)]
            if len(candidates) != 1:
                continue
            target = candidates[0]
        if target not in mapped:
            mapped[target] = item
    return [mapped.get(n) for n in expected_names]


_RISKY_PHRASES = ("suggests the body is fighting", "suggests the kidneys are not filtering", "impaired kidney function", "liver inflammation or injury",
                  "damage to liver cells", "possible infection or inflammation", "possible inflammation, infection, or malignancy", "hyperglycemia",
                  "you have", "is diagnosed", "confirms", "definitely", "diagnosis of")


def _model_text_is_usable(text: str, result: NormalizedResult) -> bool:
    lowered = text.casefold()
    if len(text.split()) < 8 or any(p in lowered for p in _RISKY_PHRASES):
        return False
    name, direction = result.test_name, result.status.value
    if direction == "high" and name == "hemoglobin" and any(t in lowered for t in ("low hemoglobin", "anemia", "iron deficiency", "blood loss")):
        return False
    if direction == "low" and name == "hemoglobin" and any(t in lowered for t in ("high hemoglobin", "elevated hemoglobin")):
        return False
    if direction == "low" and name in {"creatinine", "alt", "ast"} and any(t in lowered for t in ("impairment", "failure", "dysfunction", "liver disorder")):
        return False
    return True


# --------------------------------------------------------------------------- #
# Deterministic text builders
# --------------------------------------------------------------------------- #
def _finding_label(result: NormalizedResult, profile: TestProfile | None, canon_value: float | None) -> str:
    name, status = result.test_name, result.status
    if profile is None:
        side = {Abnormality.HIGH: "above", Abnormality.LOW: "below", Abnormality.ABNORMAL: "differs from expected"}[status]
        return f"{name}: result {side} laboratory reference (test not in knowledge base; no diagnostic label available)"
    if result.result_type != "numeric" and status == Abnormality.ABNORMAL:
        return profile.state_finding.get(result.result_state or "", f"{name}: {result.result_state or result.normalized_value} (expected {result.expected_state})")
    if name == "hba1c" and status == Abnormality.HIGH and canon_value is not None:
        return ("Diabetes-range HbA1c (>=6.5%)" if canon_value >= 6.5 else "Prediabetes-range HbA1c (5.7-6.4%)" if canon_value >= 5.7 else profile.high_finding)
    if name == "glucose" and status == Abnormality.HIGH and canon_value is not None and canon_value >= 200:
        return "Marked hyperglycemia (diabetes-range if confirmed)"
    if name == "tsh" and status == Abnormality.LOW and canon_value is not None and canon_value < 0.01:
        return "Undetectable / fully suppressed TSH"
    if name == "synovial fluid wbc" and status == Abnormality.HIGH and canon_value is not None:
        return "Inflammatory-range synovial fluid WBC" if canon_value >= 2000 else "Mildly raised synovial fluid WBC (non-inflammatory range, <2,000/uL)"
    label = profile.high_finding if status == Abnormality.HIGH else profile.low_finding
    return label or (f"Low {name}" if status == Abnormality.LOW else f"Elevated {name}")


def _significance(finding: str, severity: Severity, result: NormalizedResult, profile: TestProfile | None, causes: list[str],
                  risk: CriticalAssessment, flags: list[str], limitations: list[str]) -> str:
    parts: list[str] = []
    if risk.reason and risk.urgent_action_required:
        parts.append(risk.reason)
    sev_txt = f" ({severity.value})" if severity not in (Severity.UNDETERMINED, Severity.NOT_APPLICABLE) else ""
    if result.result_type == "numeric":
        parts.append(f"{finding}{sev_txt}: {result.test_name} {result.normalized_value:g}{(' ' + result.unit) if result.unit else ''} against a reference of {result.reference_range}.")
    else:
        parts.append(f"{finding}: reported '{result.normalized_value}' where '{result.expected_state}' is expected.")
    if causes:
        parts.append("Common causes: " + "; ".join(causes[:5]) + ".")
    parts.extend(f"{x[:1].upper()}{x[1:].rstrip('.')}." for x in limitations[:2])
    hard = [f for f in flags if not f.startswith("note:")] or [f[5:].strip() for f in flags]
    if hard:
        parts.append("Data quality: " + hard[0].rstrip('.') + ".")
    parts.append(NOT_A_DIAGNOSIS)
    return " ".join(parts)


def _limitations(result: NormalizedResult, profile: TestProfile | None, canon: float | None, implausible: bool,
                 by_name: dict[str, NormalizedResult], unusable: set[str]) -> list[str]:
    out: list[str] = []
    if profile is None:
        return ["test is not in the clinical knowledge base; only range-based comparison is possible"]
    if profile.note:
        out.append(profile.note)
    if result.result_type == "numeric":
        if (profile.low_nonspecific and result.status == Abnormality.LOW):
            out.append("low values of this analyte are usually clinically nonspecific")
        if canon == 0 and not implausible:
            out.append("reported as 0; this is probably below the assay's quantitation limit - ask the laboratory for the reported detection limit (e.g. '<0.01')")
        if result.unit is None:
            out.append("no unit supplied: unit-dependent severity bands and critical rules were not applied")
        if result.test_name == "calcium" and ("albumin" in unusable or "albumin" not in by_name):
            out.append("albumin-corrected calcium cannot be calculated reliably (albumin missing or unreliable)")
        if result.test_name == "hba1c" and ((("hemoglobin" in by_name) and by_name["hemoglobin"].status == Abnormality.LOW) or (("reticulocyte count" in by_name) and by_name["reticulocyte count"].status == Abnormality.HIGH)):
            out.append("HbA1c may be unreliable with anemia or altered red-cell turnover")
        if result.test_name == "potassium" and result.status == Abnormality.HIGH:
            out.append("exclude pseudohyperkalemia from hemolysis before acting on a non-urgent value")
    if result.result_type != "numeric" and result.reference_range_source != "laboratory supplied":
        out.append("expected state taken from a catalog default, not from the laboratory")
    return out


# --------------------------------------------------------------------------- #
# Final-output semantic validation
# --------------------------------------------------------------------------- #
def _prioritise_context(abnormal: list[AbnormalValue], cap: int = 10) -> list[str]:
    """Panel-level context request: only material items that change an urgent/critical or
    unverifiable result, or that several abnormal tests depend on. Per-test lists stay complete."""
    material_by_item: list[tuple[AbnormalValue, list[str]]] = []
    for a in abnormal:
        profile = get_profile(a.test_name)
        mat = {c.label for c in (profile.context if profile else ()) if c.material}
        material_by_item.append((a, [m for m in a.missing_context if m in mat]))
    counts = Counter(m for _, ms in material_by_item for m in ms)
    chosen: dict[str, int] = {}
    for a, ms in material_by_item:
        gating = a.action_priority in ("critical", "urgent") or a.criticality_status in ("specimen_unverified", "unit_unverified")
        for m in ms:
            if gating or counts[m] >= 3:
                chosen[m] = chosen.get(m, 0) + (3 if gating else 1) + counts[m]
    return [m for m, _ in sorted(chosen.items(), key=lambda kv: -kv[1])][:cap]


def _validate_final_output(output: LabOutput, results: list[NormalizedResult]) -> LabOutput:
    validated = LabOutput.model_validate(output.model_dump(mode="json"))
    by_name = {r.test_name: r for r in results}
    for item in validated.abnormal_values:
        result = by_name.get(item.test_name)
        if result is None or result.status not in _ABNORMAL:
            raise LabInputError("semantic validation failed: abnormal_values contains a non-abnormal or unknown test")
        if item.status != result.status:
            raise LabInputError("semantic validation failed: status does not match comparison against the reference")
        if item.unit != result.unit or item.reference_range != result.reference_range:
            raise LabInputError("semantic validation failed: unit or reference range was not preserved")
        if item.degree_of_deviation != item.severity:
            raise LabInputError("semantic validation failed: degree_of_deviation and severity disagree")
        if item.context_required != bool(item.missing_context):
            raise LabInputError("semantic validation failed: context_required disagrees with missing_context")
        if item.severity == Severity.CRITICAL and not item.urgent_action_required:
            raise LabInputError("semantic validation failed: critical result must require urgent action")
        if item.criticality_status == "critical" and item.severity != Severity.CRITICAL:
            raise LabInputError("semantic validation failed: critical status without critical severity")
        if result.result_type != "numeric" and item.status in (Abnormality.LOW, Abnormality.HIGH):
            raise LabInputError("semantic validation failed: categorical result labelled low/high")
        if item.finding.casefold() in {"elevated", "low", "high", "abnormal"}:
            raise LabInputError("semantic validation failed: finding is not a meaningful medical/laboratory finding")
    names = {i.test_name for i in validated.abnormal_values}
    allowed = {i.finding for i in validated.abnormal_values}
    if any(f not in allowed for f in validated.clinical_findings):
        raise LabInputError("semantic validation failed: clinical_findings contains an unsupported item")
    crit = {i.test_name for i in validated.abnormal_values if i.severity == Severity.CRITICAL}
    if not crit.issubset(set(validated.critical_results)):
        raise LabInputError("semantic validation failed: critical_results is missing a critical abnormal value")
    for name in validated.critical_results:
        if name not in by_name:
            raise LabInputError("semantic validation failed: critical_results contains an unknown test")
    return validated


# --------------------------------------------------------------------------- #
# Agent
# --------------------------------------------------------------------------- #
class LaboratoryAnalysisAgent:
    """Deterministic laboratory analysis followed by optional structured interpretation.

    The deterministic layer owns: status, result state, severity, criticality, finding
    names, context requests, confidence and cross-test patterns. An LLM (if enabled)
    may only add optional per-test commentary, which is shown separately and filtered
    for unsafe wording; it can never change a classification.
    """

    def __init__(self, interpreter: Any | None = None, use_ollama: bool = True, reference_resolver: ReferenceDataResolver | None = None,
                 critical_rules: tuple[CriticalRule, ...] = DEFAULT_CRITICAL_RULES):
        self.interpreter = interpreter if interpreter is not None else (OllamaInterpreter() if use_ollama else None)
        self.fallback = FallbackInterpreter()
        self.reference_resolver = reference_resolver or ReferenceDataResolver()
        self.critical_rules = critical_rules
        self.last_model_status = ModelStatus(model_requested=use_ollama and interpreter is None, model_name=getattr(self.interpreter, "model", None))
        self.last_trace: AnalysisTrace | None = None
        self.last_internal_results: list[NormalizedResult] = []

    # ------------------------------------------------------------------ #
    def _normalize(self, model: LabInput, reference_ranges, units, specimen_types) -> list[NormalizedResult]:
        ranges, unit_map = reference_ranges or {}, units or {}
        n_ranges = {normalize_test_name(str(k)): v for k, v in ranges.items()}
        n_units = {normalize_test_name(str(k)): v for k, v in unit_map.items()}
        specimen_map = specimen_types or {}
        n_specimens = {normalize_test_name(str(k)): v for k, v in specimen_map.items()}
        results: list[NormalizedResult] = []
        for original_name, raw_value in model.tests.items():
            metadata = dict(raw_value) if isinstance(raw_value, Mapping) else {}
            value = metadata.get("value", metadata.get("result", raw_value))
            norm_original = normalize_test_name(original_name)
            name = canonical_test_name(original_name)
            profile = get_profile(original_name)
            unit = metadata.get("unit", unit_map.get(original_name, n_units.get(norm_original, n_units.get(name))))
            specimen = metadata.get("specimen_type", specimen_map.get(original_name, n_specimens.get(norm_original, n_specimens.get(name))))
            raw_range = ranges.get(original_name, n_ranges.get(norm_original, n_ranges.get(name)))
            source = "laboratory supplied" if raw_range is not None else "unavailable"
            if raw_range is None:
                approved = self.reference_resolver.resolve(name, unit)
                if approved is not None:
                    raw_range = {"lower": approved.lower_bound, "upper": approved.upper_bound, "label": f"{approved.lower_bound} - {approved.upper_bound}"}
                    source = approved.provenance or approved.source_name
                    unit = unit or approved.unit
            common = dict(original_name=original_name, test_name=name, original_value=value, unit=unit, canonical_test_name=name,
                          category=profile.category if profile else "unclassified laboratory", specimen_type=specimen)
            numeric = isinstance(value, (int, float)) and not isinstance(value, bool)
            if numeric:
                try:
                    low, high, text = parse_reference_range(raw_range)
                except ValueError as exc:
                    raise LabInputError(f"{original_name}: {exc}") from exc
                results.append(NormalizedResult(normalized_value=float(value), reference_range=text, lower_bound=low, upper_bound=high,
                                                status=classify(float(value), low, high), result_type="numeric", reference_range_source=source, **common))
                continue
            # ---- categorical / structured -------------------------------------
            normalized_value = str(value).strip() if isinstance(value, str) else value
            result_type = "qualitative" if isinstance(value, str) and not normalized_value.replace(".", "", 1).isdigit() else "structured"
            state = normalize_state(normalized_value) if result_type == "qualitative" else None
            if profile is not None and profile.kind == "informational":
                exp = normalize_state(raw_range.strip()) if isinstance(raw_range, str) and raw_range.strip() else None
                results.append(NormalizedResult(normalized_value=normalized_value, reference_range="not applicable (patient characteristic)", status=Abnormality.INFORMATIONAL,
                                                result_type="qualitative", result_state=state, expected_state=exp, reference_range_source="not applicable", **common))
                continue
            expected, exp_source = None, source
            if isinstance(raw_range, str) and raw_range.strip():
                try:
                    parse_reference_range(raw_range)           # a numeric range cannot describe a categorical result
                except ValueError:
                    expected = raw_range.strip()
            elif isinstance(raw_range, Mapping):
                expected = raw_range.get("expected", raw_range.get("expected_result"))
            if expected is None and profile is not None and profile.kind == "qualitative" and profile.expected_state:
                expected, exp_source = profile.expected_state, "catalog default expectation"
            if expected is not None and state is not None:
                status = Abnormality.NORMAL if normalize_state(expected) == state else Abnormality.ABNORMAL
                text = str(expected)
            else:
                status, text, exp_source = Abnormality.UNKNOWN, "unavailable", "unavailable"
            results.append(NormalizedResult(normalized_value=normalized_value, reference_range=text, status=status, result_type=result_type,
                                            result_state=state, expected_state=(normalize_state(expected) if expected is not None else None), reference_range_source=exp_source, **common))
        return results

    # ------------------------------------------------------------------ #
    def _model_pass(self, results, abnormal_results, patient_context):
        """Run the optional interpreter. Returns (interpretation, per-test commentary list, source, fallback info)."""
        fallback_used, error_code, error_text = False, None, None
        commentary: list[str] = [""] * len(abnormal_results)
        interpretation, source = "", "rule-based (Ollama disabled)"
        if self.interpreter is None:
            fb = self.fallback.interpret(results, patient_context)
            self.last_model_status = ModelStatus(model_requested=False, model_name=None, model_used=False, model_succeeded=False, fallback_used=False)
            return fb.interpretation, commentary, source, None, None
        self.last_model_status = ModelStatus(model_requested=True, model_name=getattr(self.interpreter, "model", None), model_used=True)
        try:
            start = monotonic()
            raw = self.interpreter.interpret(results, patient_context)
            if isinstance(raw, StructuredInterpretation):
                parsed = raw
            elif isinstance(raw, str) and not isinstance(self.interpreter, OllamaInterpreter):
                parsed = StructuredInterpretation(raw.strip(), self.fallback.interpret(results, patient_context).possible_significance, 0.0)
            else:
                parsed = parse_structured_response(raw)
            if parsed.findings and all(f.test_name for f in parsed.findings):
                mapped = _map_named_model_findings(parsed.findings, abnormal_results)
                commentary = [f.significance if f else "" for f in mapped]
            else:
                used: set[int] = set()
                for text in parsed.possible_significance:
                    cands = [i for i, r in enumerate(abnormal_results) if _significance_is_mappable(text, r) and i not in used]
                    if len(cands) == 1:
                        commentary[cands[0]] = text
                        used.add(cands[0])
                    elif not cands and len(abnormal_results) == 1 and not used:
                        commentary[0] = text
                        used.add(0)
            self.last_model_status.model_succeeded = True
            self.last_model_status.request_duration = monotonic() - start
            self.last_model_status.warnings = list(parsed.warnings)
            return parsed.interpretation, commentary, "MedGemma/Ollama (commentary only) + deterministic rules", None, None
        except InterpretationError as exc:
            fallback_used, error_code, error_text = True, getattr(exc, "code", "interpretation_error"), str(exc)
        except Exception as exc:  # noqa: BLE001 - never let a model failure break the deterministic result
            fallback_used, error_code, error_text = True, "unexpected_interpretation_error", str(exc)
        fb = self.fallback.interpret(results, patient_context)
        self.last_model_status.model_succeeded = False
        self.last_model_status.fallback_used = True
        self.last_model_status.error_code = error_code
        self.last_model_status.error = error_text
        return fb.interpretation, commentary, "rule-based (model failed)", error_code, error_text

    # ------------------------------------------------------------------ #
    def analyze(self, payload: LabInput | dict[str, Any], reference_ranges: Mapping[str, Any] | None = None, units: Mapping[str, str] | None = None,
                patient_context: Any | None = None, specimen_types: Mapping[str, str] | None = None, methods: Mapping[str, str] | None = None) -> LabOutput:
        started = datetime.now(timezone.utc)
        model = parse_lab_input(payload)
        results = self._normalize(model, reference_ranges, units, specimen_types)
        by_name = {r.test_name: r for r in results}
        self.last_internal_results = results
        abnormal_results = [r for r in results if r.status in _ABNORMAL]

        # 1. Independent critical-value validation of EVERY supplied test.
        risk_by_name = {r.test_name: assess_criticality(r, self.critical_rules) for r in results}

        # 2. Data integrity: per-test plausibility + cross-test consistency.
        flags: dict[str, list[str]] = {}
        for r in results:
            p = plausibility_flag(r, get_profile(r.test_name))
            if p:
                flags.setdefault(r.test_name, []).append(p)
        cross_flags, panel_flags = cross_checks(results)
        for name, msgs in cross_flags.items():
            for m in msgs:
                if m not in flags.setdefault(name, []):
                    flags[name].append(m)
        unusable = {n for n, msgs in flags.items() if any(m.startswith(("implausible", "inconsistent", "discordant")) for m in msgs)}

        # 3. Cross-test patterns (only from verified results).
        patterns = detect_patterns(results, unusable)

        # 4. Optional model commentary.
        interpretation, commentary, source, error_code, error_text = self._model_pass(results, abnormal_results, patient_context)

        # 5. Build abnormal values.
        abnormal: list[AbnormalValue] = []
        all_missing_material: list[str] = []
        followups_critical: list[str] = []
        followups_other: list[str] = []
        for idx, result in enumerate(abnormal_results):
            profile = get_profile(result.test_name)
            risk = risk_by_name[result.test_name]
            item_flags = flags.get(result.test_name, [])
            implausible = any(f.startswith("implausible") for f in item_flags)
            canon, unit_ok = (to_canonical(profile, float(result.normalized_value), result.unit) if result.result_type == "numeric" else (None, False))
            sev, basis = grade_severity(result, profile, risk, implausible)
            finding = _finding_label(result, profile, canon)
            causes = list((profile.high_causes if result.status == Abnormality.HIGH else profile.low_causes) if profile and result.result_type == "numeric" else (profile.state_causes if profile else ()))
            missing, material = select_context(profile, result.status, patient_context)
            all_missing_material.extend(material)
            limitations = _limitations(result, profile, canon, implausible, by_name, unusable)
            confidence, why = calibrate_confidence(result, profile, unit_ok=unit_ok or result.result_type != "numeric", implausible=implausible, flags=item_flags,
                                                   material_missing=material, expected_from_default=result.reference_range_source == "catalog default expectation")
            followup = list(profile.followup[:4]) if profile else []
            if risk.urgent_action_required:
                followups_critical.extend(followup[:2])
            else:
                followups_other.extend(followup[:2])
            sig = _significance(finding, sev, result, profile, causes, risk, item_flags, limitations)
            note = commentary[idx] if idx < len(commentary) else ""
            commentary_ok = note if note and _model_text_is_usable(note, result) else None
            abnormal.append(AbnormalValue(
                test_name=result.test_name, value=result.normalized_value, unit=result.unit, reference_range=result.reference_range, status=result.status,
                degree_of_deviation=sev, severity=sev, severity_basis=basis, finding=finding, significance=sig, context_required=bool(missing), missing_context=missing,
                urgent_action_required=risk.urgent_action_required, criticality_reason=risk.reason, critical_rule_id=risk.rule_id, criticality_status=risk.status,
                confidence=confidence, confidence_rationale=why, canonical_test_name=result.canonical_test_name, category=result.category, specimen_type=result.specimen_type,
                result_type=result.result_type, result_state=result.result_state, reference_range_source=result.reference_range_source,
                action_priority=action_priority(sev, risk, result, profile, implausible), possible_causes=causes[:6], suggested_followup=followup,
                data_quality_flags=item_flags, interpretation_limitations=limitations, model_commentary=commentary_ok))
        # order: most urgent first, then input order
        rank = {"critical": 0, "urgent": 1, "prompt": 2, "routine": 3}
        order = {r.test_name: i for i, r in enumerate(results)}
        abnormal.sort(key=lambda a: (rank.get(a.action_priority, 3), order.get(a.test_name, 0)))

        # 6. Unknown / informational / audit.
        unknown = [UnknownResult(test_name=r.test_name, value=r.normalized_value, result_type=r.result_type,
                                 reason=("reference interval unavailable" if r.result_type == "numeric" else "qualitative result has no expected-result rule or assay context"),
                                 canonical_test_name=r.canonical_test_name, category=r.category, criticality_status=risk_by_name[r.test_name].status)
                   for r in results if r.status == Abnormality.UNKNOWN]
        informational = []
        for r in results:
            if r.status != Abnormality.INFORMATIONAL:
                continue
            note = get_profile(r.test_name).note if get_profile(r.test_name) else ""
            if r.expected_state and r.result_state and r.expected_state != r.result_state:
                note += (f" The supplied 'expected' value ({r.expected_state}) differs from the reported value ({r.result_state}); this is not an abnormal result, "
                         "but compare with the patient's historical blood-bank record - an unexplained change in blood group suggests a specimen or identity error.")
            informational.append(InformationalResult(test_name=r.test_name, value=r.normalized_value, category=r.category, note=note.strip()))
        audit = [CriticalAuditEntry(test_name=r.test_name, value=r.normalized_value, unit=r.unit, criticality_status=risk_by_name[r.test_name].status,
                                    rule_id=risk_by_name[r.test_name].rule_id, detail=risk_by_name[r.test_name].reason)
                 for r in results if has_rule(r.test_name, self.critical_rules)]
        critical_results = [r.test_name for r in results if risk_by_name[r.test_name].critical]
        urgent_results = [r.test_name for r in results if risk_by_name[r.test_name].urgent_action_required and not risk_by_name[r.test_name].critical]

        # 7. Aggregates.
        counts = Counter(r.status for r in results)
        n_low, n_high, n_cat = counts[Abnormality.LOW], counts[Abnormality.HIGH], counts[Abnormality.ABNORMAL]
        findings = list(dict.fromkeys(a.finding for a in abnormal))
        all_flags = list(dict.fromkeys(m for msgs in flags.values() for m in msgs))
        for m in panel_flags:
            if m not in all_flags:
                all_flags.append(m)
        for r in results:
            rk = risk_by_name[r.test_name]
            if rk.status == "unit_unverified" and "would reach" in rk.reason:
                all_flags.append(f"{r.test_name}: {rk.reason}")
        missing_top = _prioritise_context(abnormal)
        for p in patterns:
            if p.urgency == "urgent":
                followups_critical.extend(p.suggested_correlation[:3])
            else:
                followups_other.extend(p.suggested_correlation[:2])
        followup_all = list(dict.fromkeys(followups_critical + followups_other))[:25]

        def label(a: AbnormalValue) -> str:
            return f"{a.test_name} ({a.result_state if a.result_type != 'numeric' and a.result_state else a.status.value})"
        urgent_patterns = [p.pattern for p in patterns if p.urgency == "urgent"]
        note = f" Model error [{error_code}]: {error_text}." if error_code else ""
        if not error_code and self.last_model_status.warnings:
            note = " Model output was partly malformed; valid parts were kept and deterministic rules filled the rest (" + "; ".join(self.last_model_status.warnings[:3]) + ")."
        summary = (f"Analyzed {len(results)} test(s): {n_low + n_high + n_cat} abnormal ({n_low} low, {n_high} high, {n_cat} categorical), {counts[Abnormality.NORMAL]} normal, "
                   f"{counts[Abnormality.UNKNOWN]} unknown, {counts[Abnormality.INFORMATIONAL]} informational. "
                   f"Critical results: {', '.join(critical_results) or 'none'}. Urgent results: {', '.join(urgent_results) or 'none'}. "
                   f"Key patterns: {'; '.join(p.pattern for p in patterns) or 'none identified'}. "
                   f"Urgent patterns: {'; '.join(urgent_patterns) or 'none'}. "
                   f"Data-quality concerns: {len(unusable)} result(s) need verification before interpretation ({', '.join(sorted(unusable)) or 'none'}). "
                   f"Abnormal findings: {', '.join(label(a) for a in abnormal) or 'none'}. "
                   f"Material missing context: {', '.join(missing_top) or 'none'}. Interpretation source: {source}."
                   f"{' Observed laboratory abnormalities require clinical correlation; this is not a diagnosis.' if abnormal else ''}{note}")
        trace = AnalysisTrace(start_time=started, number_of_tests=len(results), number_of_normal_values=counts[Abnormality.NORMAL], number_of_low_values=n_low,
                              number_of_high_values=n_high, number_of_unknown_values=counts[Abnormality.UNKNOWN], model=self.last_model_status,
                              input_summary=f"{len(results)} structured laboratory test(s)")
        trace.finish()
        self.last_trace = trace
        output = LabOutput(abnormal_values=abnormal, summary=summary, clinical_patterns=patterns, clinical_findings=findings, missing_context=missing_top,
                           recommended_followup_tests=followup_all, critical_results=critical_results, urgent_results=urgent_results, data_quality_flags=all_flags,
                           unknown_results=unknown, informational_results=informational, critical_value_audit=audit)
        return _validate_final_output(output, results)
