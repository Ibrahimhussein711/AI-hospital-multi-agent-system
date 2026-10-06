from __future__ import annotations
from collections.abc import Mapping
from datetime import datetime, timezone
from time import monotonic
from typing import Any
from .parser import LabInputError, normalize_test_name, parse_lab_input
from .ranges import classify, parse_reference_range
from .schemas import AbnormalValue, ClinicalPattern, Confidence, LabInput, LabOutput, NormalizedResult, Severity
from .interpreter import FallbackInterpreter, InterpretationError, OllamaInterpreter, StructuredFinding, StructuredInterpretation, parse_structured_response
from .observability import AnalysisTrace, ModelStatus
from .reference_data import ReferenceDataResolver

def _test_tokens(name: str) -> set[str]:
    tokens = {part for part in normalize_test_name(name).split() if len(part) > 1}
    joined = "".join(tokens)
    if joined:
        tokens.add(joined)
    return tokens

def _significance_is_mappable(text: str, result: NormalizedResult) -> bool:
    lowered = text.casefold()
    tokens = _test_tokens(result.test_name)
    aliases = {"wbc": {"wbc", "white blood cell", "leukocyt", "leukopenia", "leukocytosis"}, "platelet": {"platelet", "thrombocyt"}, "hemoglobin": {"hemoglobin", "haemoglobin", "hb", "anemia", "anaemia"}}
    for token in list(tokens):
        aliases_key = token.rstrip("s")
        if aliases_key in aliases:
            tokens.update(aliases[aliases_key])
    return any(token in lowered for token in tokens)

def _canonical_model_test_name(name: str) -> str:
    """Canonicalize common model labels without guessing arbitrary tests."""
    normalized = normalize_test_name(name).replace("(", " ").replace(")", " ")
    normalized = " ".join(normalized.split())
    aliases = {
        "wbc count": "wbc", "white blood cell count": "wbc", "white blood cells": "wbc",
        "white blood cell": "wbc", "leukocyte count": "wbc", "leukocytes": "wbc",
        "hb": "hemoglobin", "hgb": "hemoglobin", "hemoglobin level": "hemoglobin",
        "haemoglobin": "hemoglobin", "haemoglobin level": "hemoglobin",
        "platelet": "platelets", "platelet count": "platelets", "platelet level": "platelets",
        "plt": "platelets", "blood glucose": "glucose", "fasting glucose": "glucose",
        "glucose level": "glucose", "serum creatinine": "creatinine", "creatinine level": "creatinine",
        "alanine aminotransferase": "alt", "alt level": "alt", "aspartate aminotransferase": "ast",
        "ast level": "ast",
    }
    return aliases.get(normalized, normalized)

def _map_named_model_findings(findings: list[StructuredFinding], expected: list[NormalizedResult]) -> list[StructuredFinding | None] | None:
    """Map named findings, preserving safe gaps when the model omits tests.

    MedGemma sometimes puts a clinical label (for example ``Leukopenia`` or
    ``Elevated ALT``) in ``test_name``. Those labels are accepted only when
    the combined name/finding/significance text identifies exactly one
    supplied test. Unknown, ambiguous, and duplicate entries are ignored;
    they are never assigned by position or guesswork.
    """
    expected_names = [result.test_name for result in expected]
    expected_canonical = {_canonical_model_test_name(name): name for name in expected_names}
    mapped: dict[str, StructuredFinding] = {}
    for item in findings:
        candidate = _canonical_model_test_name(item.test_name)
        target = expected_canonical.get(candidate)
        if target is None:
            evidence = " ".join(filter(None, (item.test_name, item.finding, item.significance)))
            candidates = [result.test_name for result in expected if _significance_is_mappable(evidence, result)]
            if len(candidates) != 1:
                continue
            target = candidates[0]
        if target in mapped:
            continue
        mapped[target] = item
    return [mapped.get(name) for name in expected_names]

def _context_text(patient_context: Any) -> str:
    if isinstance(patient_context, Mapping):
        return " ".join(f"{k} {v}" for k, v in patient_context.items()).casefold()
    return str(patient_context or "").casefold()

def _missing_context(result: NormalizedResult, patient_context: Any) -> list[str]:
    context = _context_text(patient_context)
    def present(*terms: str) -> bool:
        return any(term.casefold() in context for term in terms)
    if result.test_name in {"glucose", "blood glucose", "fasting glucose"}:
        return [] if present("fasting", "non-fasting", "nonfasting") else ["fasting_status"]
    if result.test_name == "creatinine":
        required = [("age", "age"), ("sex", "biological sex", "gender"), ("eGFR", "egfr"), ("baseline creatinine", "baseline"), ("hydration status", "hydration")]
        return [label for label, *terms in required if not present(*terms)]
    return []

def _severity(result: NormalizedResult) -> Severity:
    if result.status.value not in {"low", "high"} or result.lower_bound is None or result.upper_bound is None or result.upper_bound <= result.lower_bound:
        return Severity.UNDETERMINED
    # Severity is intentionally limited to tests with simple, defensible
    # domain-specific heuristics. A range comparison alone is not a clinical
    # severity scale; unknown tests therefore remain undetermined.
    name, value, lower, upper = result.test_name, result.normalized_value, result.lower_bound, result.upper_bound
    if name in {"hemoglobin", "hb"} and result.status.value == "low":
        ratio = value / lower
        return Severity.MARKED if ratio <= 0.65 else Severity.MODERATE if ratio <= 0.80 else Severity.MILD if ratio <= 0.90 else Severity.SLIGHT
    if name in {"hemoglobin", "hb"} and result.status.value == "high":
        ratio = value / upper
        return Severity.MILD if ratio <= 1.20 else Severity.MODERATE if ratio <= 1.50 else Severity.MARKED
    if result.status.value == "low" and name in {"wbc", "white blood cell count", "white blood cells", "platelets", "platelet count", "glucose", "blood glucose", "fasting glucose", "creatinine", "alt", "alanine aminotransferase", "ast", "aspartate aminotransferase"}:
        ratio = value / lower if lower else 0
        if ratio >= 0.85: return Severity.SLIGHT
        if ratio >= 0.65: return Severity.MILD
        if ratio >= 0.40: return Severity.MODERATE
        return Severity.MARKED
    if result.status.value == "high" and name in {"glucose", "blood glucose", "fasting glucose"}:
        ratio = value / upper
        if ratio <= 1.20: return Severity.MILD
        if ratio <= 1.40: return Severity.MODERATE
        return Severity.MARKED
    if result.status.value == "high" and name in {"platelets", "platelet count"}:
        ratio = value / upper
        if ratio <= 1.20: return Severity.MILD
        if ratio <= 1.50: return Severity.MODERATE
        return Severity.MARKED
    if result.status.value == "high" and name in {"wbc", "white blood cell count", "white blood cells", "creatinine", "alt", "alanine aminotransferase", "ast", "aspartate aminotransferase", "platelets", "platelet count"}:
        ratio = value / upper
        if ratio <= 1.15: return Severity.SLIGHT
        if ratio <= 1.35: return Severity.MILD
        if ratio <= 1.75: return Severity.MODERATE
        return Severity.MARKED
    return Severity.UNDETERMINED

def _finding_name(result: NormalizedResult) -> str:
    name = result.test_name
    if name in {"wbc", "white blood cell count", "white blood cells"} and result.status.value == "high": return "Leukocytosis"
    if name in {"wbc", "white blood cell count", "white blood cells"} and result.status.value == "low": return "Leukopenia"
    if name in {"hemoglobin", "hb"} and result.status.value == "low": return "Anemia"
    if name in {"hemoglobin", "hb"} and result.status.value == "high": return "Elevated hemoglobin"
    if "platelet" in name and result.status.value == "high": return "Thrombocytosis"
    if "platelet" in name and result.status.value == "low": return "Thrombocytopenia"
    if name in {"alt", "alanine aminotransferase"} and result.status.value == "high": return "Elevated ALT"
    if name in {"alt", "alanine aminotransferase"} and result.status.value == "low": return "Low ALT"
    if name in {"ast", "aspartate aminotransferase"} and result.status.value == "high": return "Elevated AST"
    if name in {"ast", "aspartate aminotransferase"} and result.status.value == "low": return "Low AST"
    if name in {"creatinine"} and result.status.value == "high": return "Elevated creatinine"
    if name in {"creatinine"} and result.status.value == "low": return "Low creatinine"
    if name in {"glucose", "blood glucose", "fasting glucose"} and result.status.value == "high": return "Elevated glucose"
    if name in {"glucose", "blood glucose", "fasting glucose"} and result.status.value == "low": return "Low glucose"
    return f"{name} {result.status.value}"

def _useful_fallback_significance(result: NormalizedResult, severity: Severity) -> str:
    name = result.test_name
    if result.status.value == "low":
        low_text = {
            "wbc": "Low WBC count (leukopenia) may occur with certain infections, medications, autoimmune conditions, bone marrow disorders, or other causes",
            "white blood cell count": "Low WBC count (leukopenia) may occur with certain infections, medications, autoimmune conditions, bone marrow disorders, or other causes",
            "platelet count": "Thrombocytopenia is present. Low platelet counts can occur in several clinical contexts, including reduced production, increased destruction, or sequestration",
            "platelets": "Thrombocytopenia is present. Low platelet counts can occur in several clinical contexts, including reduced production, increased destruction, or sequestration",
            "glucose": "Low glucose is present. This may be clinically significant and can have several possible causes. Interpretation depends on symptoms, fasting status, medications, and other clinical context",
            "blood glucose": "Low glucose is present. This may be clinically significant and can have several possible causes. Interpretation depends on symptoms, fasting status, medications, and other clinical context",
            "fasting glucose": "Low glucose is present. This may be clinically significant and can have several possible causes. Interpretation depends on symptoms, fasting status, medications, and other clinical context",
            "creatinine": "Low creatinine can be associated with lower muscle mass, nutritional status, or individual factors. The isolated result does not establish kidney impairment or its underlying cause",
            "alt": "Low ALT is present. Low ALT is generally a nonspecific laboratory finding and does not by itself establish a liver disorder",
            "ast": "Low AST is present. Low AST is generally a nonspecific laboratory finding and does not by itself establish a liver disorder",
        }.get(name, f"The {name} result is below the supplied reference range and possible significance is uncertain")
        if "does not establish" in low_text.casefold():
            return low_text + ("." if not low_text.endswith(".") else "")
        return f"{low_text}. The result alone does not establish the underlying cause or a confirmed diagnosis."
    if result.status.value == "high" and name in {"hemoglobin", "hb"}:
        return ("Elevated hemoglobin is present. It may be associated with dehydration, chronic hypoxia, "
                "or other individual factors. The result alone does not establish the underlying cause "
                "or a confirmed diagnosis.")
    causes = {
        "wbc": "infection, inflammation, stress, or medication effects",
        "white blood cell count": "infection, inflammation, stress, or medication effects",
        "platelets": "reactive inflammation, infection, or iron deficiency",
        "hemoglobin": "blood loss, iron deficiency, nutritional deficiency, or chronic disease",
        "hb": "blood loss, iron deficiency, nutritional deficiency, or chronic disease",
        "glucose": "fasting status, stress response, medication effects, or impaired glucose regulation; fasting status is required for appropriate interpretation",
        "blood glucose": "fasting status, stress response, medication effects, or impaired glucose regulation; fasting status is required for appropriate interpretation",
        "fasting glucose": "fasting status, stress response, medication effects, or impaired glucose regulation; fasting status is required for appropriate interpretation",
        "creatinine": "hydration status, medication effects, muscle mass, or kidney-related causes",
        "alt": "medications, metabolic factors, or liver-related causes; interpretation should consider other liver tests and clinical context",
        "ast": "medications, metabolic factors, or liver-related causes; interpretation should consider other liver tests and clinical context",
    }.get(name, "multiple possible causes that require clinical context")
    qualifier = result.status.value
    severity_note = f" ({severity.value})" if severity != Severity.UNDETERMINED else ""
    return f"The {name} result is {qualifier}{severity_note} relative to the supplied reference range and may be associated with {causes}. Clinical correlation is required; this is not a confirmed diagnosis."

def _model_significance_is_too_definitive(text: str) -> bool:
    lowered = text.casefold()
    risky_phrases = (
        "suggests the body is fighting",
        "suggests the kidneys are not filtering",
        "impaired kidney function",
        "liver inflammation or injury",
        "damage to liver cells",
        "possible infection or inflammation",
        "possible inflammation, infection, or malignancy",
        "hyperglycemia",
    )
    return any(phrase in lowered for phrase in risky_phrases)

def _medical_safety_guard(text: str, result: NormalizedResult) -> bool:
    """Return True when model prose violates an explicit medical safety rule."""
    lowered = text.casefold()
    name, direction = result.test_name, result.status.value
    if direction == "high" and name in {"hemoglobin", "hb"} and any(term in lowered for term in (
        "low hemoglobin", "low haemoglobin", "anemia", "anaemia", "iron deficiency",
        "blood loss", "nutritional deficiency", "low oxygen-carrying capacity",
    )):
        return True
    if direction == "low" and name in {"hemoglobin", "hb"} and any(term in lowered for term in ("high hemoglobin", "elevated hemoglobin")):
        return True
    if direction == "low" and name == "creatinine" and any(term in lowered for term in (
        "renal impairment", "kidney impairment", "kidney failure", "impaired kidney function", "kidney dysfunction", "kidney function impairment",
    )):
        return True
    if direction == "low" and name in {"alt", "alanine aminotransferase", "ast", "aspartate aminotransferase"} and any(term in lowered for term in (
        "decreased liver mass", "decreased liver synthesis", "decreased liver function", "liver failure", "liver dysfunction", "liver disorder", "impaired liver function",
    )):
        return True
    if direction == "low" and name in {"wbc", "white blood cell count", "white blood cells"} and any(term in lowered for term in (
        "decreased infection", "decreased inflammation", "reduced infection", "reduced inflammation", "decreased immune response", "reduced immune response", "impaired immune response",
    )):
        return True
    if name in {"glucose", "blood glucose", "fasting glucose"} and "leukopenia" in lowered:
        return True
    return False

def _patterns(results: list[NormalizedResult]) -> list[ClinicalPattern]:
    names = {r.test_name: r.status.value for r in results}
    out = []
    platelets_high = any(names.get(n) == "high" for n in ("platelets", "platelet count"))
    if names.get("hemoglobin") == "low" and platelets_high and names.get("wbc") == "high":
        out.append(ClinicalPattern(pattern="Anemia with thrombocytosis and leukocytosis", interpretation="This combination may reflect a reactive hematologic pattern, but the available laboratory results are insufficient to determine the underlying cause."))
    elif names.get("hemoglobin") == "low" and platelets_high:
        out.append(ClinicalPattern(pattern="Low hemoglobin with elevated platelets", interpretation="This combination may occur with reactive thrombocytosis, including iron deficiency, but the available laboratory results are insufficient to determine the cause."))
    elif names.get("wbc") == "high" and platelets_high:
        out.append(ClinicalPattern(pattern="Elevated WBC with elevated platelets", interpretation="This combination can occur with an inflammatory or infectious pattern, but the available laboratory results do not establish the cause."))
    return out

def _validate_final_output(output: LabOutput, results: list[NormalizedResult]) -> LabOutput:
    validated = LabOutput.model_validate(output.model_dump(mode="json"))
    by_name = {r.test_name: r for r in results}
    for item in validated.abnormal_values:
        result = by_name.get(item.test_name)
        if result is None or result.status.value not in {"low", "high"}:
            raise LabInputError("semantic validation failed: abnormal_values contains a non-abnormal or unknown test")
        if item.status != result.status:
            raise LabInputError("semantic validation failed: status does not match numerical comparison")
        if item.unit != result.unit or item.reference_range != result.reference_range:
            raise LabInputError("semantic validation failed: unit or reference range was not preserved")
        if not isinstance(item.missing_context, list):
            raise LabInputError("semantic validation failed: missing_context must be an array")
        if item.degree_of_deviation != item.severity:
            raise LabInputError("semantic validation failed: degree_of_deviation and severity disagree")
        if item.context_required != bool(item.missing_context):
            raise LabInputError("semantic validation failed: context_required disagrees with missing_context")
        if item.finding.casefold() in {"elevated", "low", "high", "abnormal"}:
            raise LabInputError("semantic validation failed: finding is not a meaningful medical/laboratory finding")
    allowed_findings = {item.finding for item in validated.abnormal_values}
    if any(finding not in allowed_findings for finding in validated.clinical_findings):
        raise LabInputError("semantic validation failed: clinical_findings contains an unsupported item")
    return validated

def _clinical_finding(result: NormalizedResult, severity: Severity, finding: str) -> str:
    # Findings are names, not severity/status concatenations.
    return finding

class LaboratoryAnalysisAgent:
    """Deterministic laboratory analysis followed by optional structured interpretation."""
    def __init__(self, interpreter: Any | None = None, use_ollama: bool = True, reference_resolver: ReferenceDataResolver | None = None):
        self.interpreter = interpreter if interpreter is not None else (OllamaInterpreter() if use_ollama else None)
        self.fallback = FallbackInterpreter()
        self.reference_resolver = reference_resolver or ReferenceDataResolver()
        self.last_model_status = ModelStatus(model_requested=use_ollama and interpreter is None, model_name=getattr(self.interpreter, "model", None))
        self.last_trace: AnalysisTrace | None = None
        self.last_internal_results: list[NormalizedResult] = []

    def analyze(self, payload: LabInput | dict[str, Any], reference_ranges: Mapping[str, Any] | None = None, units: Mapping[str, str] | None = None, patient_context: Any | None = None) -> LabOutput:
        started, clock = datetime.now(timezone.utc), monotonic()
        model = parse_lab_input(payload)
        ranges, unit_map = reference_ranges or {}, units or {}
        normalized_ranges = {normalize_test_name(str(k)): v for k, v in ranges.items()}
        normalized_units = {normalize_test_name(str(k)): v for k, v in unit_map.items()}
        results: list[NormalizedResult] = []
        for original_name, value in model.tests.items():
            name = normalize_test_name(original_name)
            unit = unit_map.get(original_name, normalized_units.get(name))
            raw_range = ranges.get(original_name, normalized_ranges.get(name))
            if raw_range is None:
                approved = self.reference_resolver.resolve(name, unit)
                if approved is not None:
                    raw_range = {"lower": approved.lower_bound, "upper": approved.upper_bound, "label": f"{approved.lower_bound} - {approved.upper_bound}"}
                    if unit is None: unit = approved.unit
            try:
                low, high, text = parse_reference_range(raw_range)
            except ValueError as exc:
                raise LabInputError(f"{original_name}: {exc}") from exc
            results.append(NormalizedResult(original_name=original_name, test_name=name, original_value=value, normalized_value=float(value), unit=unit, reference_range=text, lower_bound=low, upper_bound=high, status=classify(value, low, high)))
        self.last_internal_results = results
        abnormal_results = [r for r in results if r.status.value in {"low", "high"}]
        fallback_used, error_code, error_text = False, None, None
        # When Ollama is enabled, call it for every analysis, including an
        # entirely normal panel. This keeps the model path explicit and avoids
        # silently changing the interpretation source based on result status.
        if self.interpreter is not None:
            self.last_model_status = ModelStatus(model_requested=True, model_name=getattr(self.interpreter, "model", None), model_used=True)
            try:
                request_start = monotonic(); raw = self.interpreter.interpret(results, patient_context)
                parsed = raw if isinstance(raw, StructuredInterpretation) else (parse_structured_response(raw) if not (isinstance(raw, str) and not isinstance(self.interpreter, OllamaInterpreter)) else StructuredInterpretation(raw.strip(), self.fallback.interpret(results, patient_context).possible_significance, 0.0))
                significance = [""] * len(abnormal_results)
                if parsed.findings and all(item.test_name for item in parsed.findings):
                    model_findings = _map_named_model_findings(parsed.findings, abnormal_results)
                else:
                    used: set[int] = set()
                    entries = parsed.possible_significance
                    for text in entries:
                        candidates = [i for i, result in enumerate(abnormal_results) if _significance_is_mappable(text, result) and i not in used]
                        if len(candidates) > 1:
                            # Ambiguous prose is not assigned to any test;
                            # deterministic per-test text fills the gap.
                            continue
                        if candidates:
                            index = candidates[0]
                            significance[index] = text
                            used.add(index)
                        elif len(abnormal_results) == 1 and not used:
                            # A scalar/generic sentence is safe only for one
                            # abnormal test; multi-test generic text is not
                            # assigned by guesswork.
                            significance[0] = text
                            used.add(0)
                    model_findings = [None] * len(abnormal_results)
                self.last_model_status.model_succeeded = True; self.last_model_status.request_duration = monotonic() - request_start; self.last_model_status.warnings = list(parsed.warnings)
                if parsed.findings and all(item.test_name for item in parsed.findings):
                    significance = [item.significance if item else "" for item in model_findings]
                interpretation, source = parsed.interpretation, "MedGemma/Ollama"
                model_patterns = [ClinicalPattern(**p) for p in parsed.clinical_patterns]
                model_clinical_findings, model_missing = parsed.clinical_findings, parsed.missing_context
            except InterpretationError as exc:
                fallback_used, error_code, error_text = True, getattr(exc, "code", "interpretation_error"), str(exc)
                fallback = self.fallback.interpret(results, patient_context); interpretation, significance, source, model_findings = fallback.interpretation, fallback.possible_significance, "rule-based fallback (model failed)", []
                model_patterns, model_clinical_findings, model_missing = [], [], []
                self.last_model_status.model_succeeded = False; self.last_model_status.fallback_used = True; self.last_model_status.error_code = error_code; self.last_model_status.error = error_text
            except Exception as exc:
                fallback_used, error_code, error_text = True, "unexpected_interpretation_error", str(exc)
                fallback = self.fallback.interpret(results, patient_context); interpretation, significance, source, model_findings = fallback.interpretation, fallback.possible_significance, "rule-based fallback (model failed)", []
                model_patterns, model_clinical_findings, model_missing = [], [], []
                self.last_model_status.model_succeeded = False; self.last_model_status.fallback_used = True; self.last_model_status.error_code = error_code; self.last_model_status.error = error_text
        else:
            fallback = self.fallback.interpret(results, patient_context); interpretation, significance, source, model_findings = fallback.interpretation, fallback.possible_significance, ("rule-based (no abnormal findings — model call skipped)" if self.interpreter is not None else "rule-based (Ollama disabled)"), []
            self.last_model_status = ModelStatus(model_requested=False, model_name=getattr(self.interpreter, "model", None), model_used=False, model_succeeded=False, fallback_used=False)
            model_patterns, model_clinical_findings, model_missing = [], [], []
        # Ollama supplies interpretation text, but deterministic analysis owns
        # status, severity, standard finding names, context requirements, and
        # supported patterns. This prevents a model from broadening context or
        # changing a safe classification after numerical validation.
        patterns = _patterns(results)
        abnormal: list[AbnormalValue] = []; clinical_findings: list[str] = []; all_missing: set[str] = set()
        for index, result in enumerate(abnormal_results):
            sev, finding = _severity(result), _finding_name(result)
            item = model_findings[index] if index < len(model_findings) else None
            sig = item.significance if item and item.significance else (significance[index] if index < len(significance) else "")
            if source.startswith("rule-based") or _model_significance_is_too_definitive(sig) or _medical_safety_guard(sig, result) or not sig or len(sig.split()) < 5 or sig.casefold().strip(" .") in {"high", "low", f"{result.test_name} high", f"{result.test_name} low"} or sig.casefold().startswith("may be associated with high"): sig = _useful_fallback_significance(result, sev)
            missing = _missing_context(result, patient_context); all_missing.update(missing)
            context_required = bool(missing)
            item_sev = sev
            item_finding = finding
            confidence = Confidence.HIGH if result.lower_bound is not None or result.upper_bound is not None else Confidence.LOW
            abnormal.append(AbnormalValue(test_name=result.test_name, value=result.normalized_value, unit=result.unit, reference_range=result.reference_range, status=result.status, degree_of_deviation=item_sev, severity=item_sev, finding=item_finding, significance=sig, context_required=context_required, missing_context=missing, confidence=confidence))
            clinical_findings.append(_clinical_finding(result, item_sev, item_finding))
        clinical_findings = list(dict.fromkeys(clinical_findings))
        counts = {s: sum(r.status.value == s for r in results) for s in ("normal", "low", "high", "unknown")}
        note = f" Model error [{error_code}]: {error_text}." if error_code else ""
        if not error_code and self.last_model_status.warnings:
            note = " Model output was partly malformed; valid parts were kept and deterministic rules filled the rest (" + "; ".join(self.last_model_status.warnings[:3]) + ")."
        legacy_note = f" Legacy interpretation: {interpretation}" if self.interpreter is not None and not isinstance(self.interpreter, OllamaInterpreter) and not error_code else ""
        abnormal_count = counts["low"] + counts["high"]
        abnormal_labels = ", ".join(f"{r.test_name} ({r.status.value})" for r in results if r.status.value in {"low", "high"}) or "none"
        normal_labels = ", ".join(r.test_name for r in results if r.status.value == "normal") or "none"
        unknown_labels = ", ".join(f"{r.test_name} (reference range unavailable)" for r in results if r.status.value == "unknown") or "none"
        safety_note = " Observed laboratory abnormality/abnormalities require clinical correlation; this is not a diagnosis." if abnormal_count else ""
        summary = (f"Analyzed {len(results)} test(s): {abnormal_count} abnormal, {counts['normal']} normal, and {counts['unknown']} unknown. "
                   f"Abnormal findings include {abnormal_labels}. Normal findings: {normal_labels}. Unknown findings: {unknown_labels}. "
                   f"Interpretation source: {source}. Clinical patterns: {len(patterns)}. Missing context: {', '.join(sorted(all_missing)) or 'none'}."
                   f"{safety_note}{note}{legacy_note}")
        trace = AnalysisTrace(start_time=started, number_of_tests=len(results), number_of_normal_values=counts["normal"], number_of_low_values=counts["low"], number_of_high_values=counts["high"], number_of_unknown_values=counts["unknown"], model=self.last_model_status, input_summary=f"{len(results)} structured laboratory test(s)"); trace.finish(); self.last_trace = trace
        return _validate_final_output(LabOutput(abnormal_values=abnormal, summary=summary, clinical_patterns=patterns, clinical_findings=clinical_findings, missing_context=sorted(all_missing)), results)
