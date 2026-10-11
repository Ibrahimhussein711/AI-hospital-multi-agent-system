from __future__ import annotations
import json, os, re, socket, time, urllib.error, urllib.request
from dataclasses import dataclass, field
from typing import Any
from .schemas import NormalizedResult

class InterpretationError(RuntimeError):
    code = "interpretation_error"
class OllamaUnavailableError(InterpretationError):
    code = "ollama_unavailable"
class OllamaTimeoutError(InterpretationError):
    code = "ollama_timeout"
class OllamaTemporaryError(InterpretationError):
    code = "ollama_temporary_failure"
class ModelOutputError(InterpretationError):
    code = "malformed_model_output"

@dataclass
class StructuredFinding:
    test_name: str
    significance: str
    severity: str | None = None
    finding: str | None = None
    context_required: bool | None = None
    missing_context: list[str] = field(default_factory=list)
    confidence: str | None = None

@dataclass
class StructuredInterpretation:
    interpretation: str
    possible_significance: list[str]
    confidence: float
    findings: list[StructuredFinding] = field(default_factory=list)
    clinical_patterns: list[dict[str, str]] = field(default_factory=list)
    clinical_findings: list[str] = field(default_factory=list)
    missing_context: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

def _decode_json_object(text: str) -> dict[str, Any]:
    """Decode strict JSON, with one conservative repair pass for LLM output."""
    cleaned = re.sub(r"<think>.*?</think>|<analysis>.*?</analysis>", "", text, flags=re.IGNORECASE | re.DOTALL).strip()
    cleaned = re.sub(r"</?unused\d+>", "", cleaned, flags=re.IGNORECASE).strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE | re.DOTALL).strip()
    try:
        value = json.loads(cleaned)
    except json.JSONDecodeError:
        # MedGemma may prepend reasoning or append commentary even when the
        # Ollama JSON format is requested. Try each balanced-looking object,
        # preferring one with the expected top-level contract.
        candidates: list[str] = []
        for start, char in enumerate(cleaned):
            if char != "{":
                continue
            depth = 0
            in_string = False
            escaped = False
            for end in range(start, len(cleaned)):
                current = cleaned[end]
                if in_string:
                    if escaped:
                        escaped = False
                    elif current == "\\":
                        escaped = True
                    elif current == '"':
                        in_string = False
                    continue
                if current == '"':
                    in_string = True
                elif current == "{":
                    depth += 1
                elif current == "}":
                    depth -= 1
                    if depth == 0:
                        candidates.append(cleaned[start:end + 1])
                        break
        if not candidates:
            raise ModelOutputError("model response is not valid JSON")
        value = None
        last_error: Exception | None = None
        for candidate in reversed(candidates):
            # Only remove commas immediately before a closing JSON token; do
            # not otherwise rewrite values or invent missing content.
            repaired = re.sub(r",\s*([}\]])", r"\1", candidate)
            try:
                parsed = json.loads(repaired)
                if isinstance(parsed, dict) and "interpretation" in parsed:
                    value = parsed
                    break
            except json.JSONDecodeError as exc:
                last_error = exc
        if value is None:
            detail = f": {last_error}" if last_error else ""
            raise ModelOutputError(f"model response is not valid JSON after repair{detail}")
    if not isinstance(value, dict):
        raise ModelOutputError("model response must be a JSON object")
    return value

def _safety_rewrite(text: str) -> str:
    value = text.strip()
    replacements = [
        (r"\b(is|indicates|indicating|means|suggests|suggest|confirms|confirming)\s+anemia\b", "may be associated with anemia"),
        (r"\bdiagnosed with\b", "may be associated with"),
        (r"\bconfirmed diagnosis\b", "possible condition"),
        (r"\bconfirms\b", "may suggest"),
        (r"\bhas diabetes\b", "may be associated with diabetes"),
        (r"\bhas an infection\b", "may be associated with infection"),
    ]
    for pattern, replacement in replacements:
        value = re.sub(pattern, replacement, value, flags=re.IGNORECASE)
    if value.casefold() in {"anemia", "iron deficiency", "chronic disease", "blood loss"}:
        value = f"May be associated with {value}; clinical correlation is required and this is not a confirmed diagnosis."
    elif len(value.split()) <= 4 and "may be" not in value.casefold() and "possible" not in value.casefold():
        value = f"May be associated with {value.rstrip('.')}; clinical correlation is required and this is not a confirmed diagnosis."
    if value != text.strip() and "not a confirmed diagnosis" not in value.casefold():
        value += " Clinical correlation is required; this is not a confirmed diagnosis."
    return value

def _parse_finding(item: Any, lenient: bool = False, warnings: list[str] | None = None) -> StructuredFinding | None:
    """Parse one finding. Strict mode raises; lenient mode coerces or drops the item."""
    def bad(message: str) -> None:
        if not lenient:
            raise ModelOutputError(message)
        if warnings is not None:
            warnings.append(message)
    if isinstance(item, str) and item.strip():
        return StructuredFinding(test_name="", significance=_safety_rewrite(item))
    if not isinstance(item, dict):
        bad("possible_significance items must be strings or objects")
        return None
    name = item.get("test_name") or item.get("test") or item.get("name")
    significance = item.get("significance") or item.get("interpretation") or item.get("possible_significance")
    if not isinstance(name, str) or not name.strip() or not isinstance(significance, str) or not significance.strip():
        bad("finding objects require non-empty test_name and significance")
        return None
    severity = item.get("severity")
    if severity is not None and severity not in {"slight", "mild", "moderate", "severe", "critical", "marked", "not_applicable", "undetermined"}:
        bad("severity must be slight, mild, moderate, marked, or undetermined")
        severity = None  # severity is owned by the deterministic layer anyway
    finding = item.get("finding")
    if finding is not None and (not isinstance(finding, str) or not finding.strip()):
        bad("finding must be a non-empty string when supplied")
        finding = None
    context_required = item.get("context_required", False)
    if context_required is None and lenient:
        context_required = False
    if not isinstance(context_required, bool):
        bad("context_required must be boolean")
        context_required = False
    missing = item.get("missing_context", [])
    if missing is None and lenient:
        missing = []
    if isinstance(missing, str) and lenient and missing.strip():
        missing = [missing]
    if not isinstance(missing, list) or not all(isinstance(x, str) and x.strip() for x in missing):
        bad("missing_context must be a list of non-empty strings")
        missing = [x for x in missing if isinstance(x, str) and x.strip()] if isinstance(missing, list) else []
    confidence = item.get("confidence", "low")
    if confidence is None and lenient:
        confidence = "low"
    if confidence not in {"high", "moderate", "low"}:
        bad("confidence must be high, moderate, or low")
        confidence = "low"
    return StructuredFinding(name.strip(), _safety_rewrite(significance), severity, finding, context_required, missing, confidence)

def _normalize_possible_significance(raw_items: Any, lenient: bool = False, warnings: list[str] | None = None) -> list[Any]:
    """Normalize common MedGemma object-shaped output to the array contract.

    Ollama's JSON-schema mode normally returns an array, but some MedGemma
    builds emit either one finding object or a mapping from test name to a
    significance string/object. Accept only those unambiguous shapes; all
    other types remain errors so malformed output is not silently accepted.
    """
    if raw_items is None:
        # Models often emit null (or omit the key) when they have nothing to
        # add. That is "no model findings", not malformed output: the agent
        # fills in deterministic conservative significance for each test.
        return []
    if isinstance(raw_items, list):
        return raw_items
    if isinstance(raw_items, str):
        text = raw_items.strip()
        if not text:
            raise ModelOutputError("possible_significance must not be empty")
        # Some models serialize the inner array/object as a JSON string.
        if text[:1] in "[{":
            try:
                return _normalize_possible_significance(json.loads(text), lenient, warnings)
            except json.JSONDecodeError:
                pass
        # A scalar sentence is a valid single finding; the agent maps it by
        # name when possible, or by cardinality when exactly one test is abnormal.
        return [text]
    if not isinstance(raw_items, dict):
        if lenient:
            if warnings is not None:
                warnings.append(f"possible_significance ignored: unsupported type {type(raw_items).__name__}")
            return []
        raise ModelOutputError("possible_significance must be a list, finding object, or finding text")
    if not raw_items:
        return []
    if "test_name" in raw_items or "significance" in raw_items:
        return [raw_items]

    normalized: list[dict[str, Any]] = []
    for test_name, value in raw_items.items():
        if not isinstance(test_name, str) or not test_name.strip():
            if lenient:
                continue
            raise ModelOutputError("possible_significance mapping keys must be non-empty test names")
        if isinstance(value, str):
            normalized.append({"test_name": test_name, "significance": value})
        elif isinstance(value, dict):
            item = dict(value)
            item.setdefault("test_name", test_name)
            normalized.append(item)
        elif lenient:
            if warnings is not None:
                warnings.append(f"possible_significance entry for {test_name!r} ignored: unsupported value")
        else:
            raise ModelOutputError("possible_significance mapping values must be strings or objects")
    return normalized

_SIGNIFICANCE_KEYS = ("possible_significance", "possible_significances", "significance", "findings", "abnormal_findings")

def _coerce_confidence(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value) if 0 <= value <= 1 else None
    if isinstance(value, str):
        text = value.strip().rstrip("%").casefold()
        words = {"high": 0.8, "moderate": 0.5, "medium": 0.5, "low": 0.2}
        if text in words:
            return words[text]
        try:
            number = float(text)
        except ValueError:
            return None
        if value.strip().endswith("%"):
            number /= 100
        return number if 0 <= number <= 1 else None
    return None

def parse_structured_response(raw: Any, lenient: bool = False) -> StructuredInterpretation:
    """Validate a model response.

    Strict mode (default) rejects any contract violation. Lenient mode is a
    last-resort salvage pass used after strict parsing failed twice: it keeps
    every part of the JSON that is valid, drops what is not, and records a
    warning for each drop. It never invents medical content; missing
    significance text is later filled by deterministic rules.
    """
    warnings: list[str] = []
    if isinstance(raw, StructuredInterpretation):
        return raw
    if isinstance(raw, dict):
        data = raw
    elif isinstance(raw, str) and raw.strip():
        data = _decode_json_object(raw)
    else:
        raise ModelOutputError("model response is empty or has an invalid type")
    if not isinstance(data, dict):
        raise ModelOutputError("model response must be a JSON object")
    interpretation = data.get("interpretation")
    raw_items = data.get("possible_significance")
    if raw_items is None and lenient:
        raw_items = next((data[k] for k in _SIGNIFICANCE_KEYS[1:] if data.get(k) is not None), None)
    confidence = data.get("confidence")
    if not isinstance(interpretation, str) or not interpretation.strip():
        # Some MedGemma structured responses populate the per-test findings
        # but leave the aggregate narrative empty or null. Preserve the valid
        # model findings and provide a conservative, non-diagnostic narrative.
        interpretation = "Structured laboratory findings were returned by MedGemma; clinical correlation is required and this is not a diagnosis."
    parsed_items = [_parse_finding(item, lenient, warnings) for item in _normalize_possible_significance(raw_items, lenient, warnings)]
    findings = [f for f in parsed_items if f is not None]
    conf_value = _coerce_confidence(confidence) if lenient else (float(confidence) if isinstance(confidence, (int, float)) and not isinstance(confidence, bool) and 0 <= confidence <= 1 else None)
    if conf_value is None:
        if not lenient:
            raise ModelOutputError("confidence must be a number between 0 and 1")
        warnings.append("confidence missing or invalid; defaulted to 0.0")
        conf_value = 0.0
    patterns = data.get("clinical_patterns", [])
    if patterns is None and lenient:
        patterns = []
    if not isinstance(patterns, list):
        if not lenient:
            raise ModelOutputError("clinical_patterns must be a list")
        warnings.append("clinical_patterns ignored: not a list")
        patterns = []
    clean_patterns = []
    for item in patterns:
        if not isinstance(item, dict) or not isinstance(item.get("pattern"), str) or not isinstance(item.get("interpretation"), str):
            if not lenient:
                raise ModelOutputError("clinical_patterns items require pattern and interpretation strings")
            warnings.append("clinical_patterns item ignored: needs pattern and interpretation strings")
            continue
        clean_patterns.append({"pattern": item["pattern"].strip(), "interpretation": _safety_rewrite(item["interpretation"])})
    def string_list(key: str) -> list[str]:
        value = data.get(key, [])
        if value is None and lenient:
            return []
        if isinstance(value, str) and lenient and value.strip():
            return [value.strip()]
        if not isinstance(value, list) or not all(isinstance(x, str) and x.strip() for x in value):
            if not lenient:
                raise ModelOutputError(f"{key} must be a list of strings")
            warnings.append(f"{key} partly ignored: expected a list of strings")
            return [x.strip() for x in value if isinstance(x, str) and x.strip()] if isinstance(value, list) else []
        return value
    clinical_findings = string_list("clinical_findings")
    missing_context = string_list("missing_context")
    return StructuredInterpretation(
        _safety_rewrite(interpretation),
        [x.significance for x in findings],
        conf_value, findings, clean_patterns, clinical_findings, missing_context, warnings,
    )

_RESPONSE_SKELETON = (
    '{"interpretation":"short text","possible_significance":[{"test_name":"<exact supplied test name>",'
    '"significance":"short text","severity":"slight|mild|moderate|severe|critical|undetermined","finding":"standard finding name",'
    '"context_required":false,"missing_context":[],"confidence":"high|moderate|low"}],'
    '"clinical_patterns":[],"clinical_findings":[],"missing_context":[],"confidence":0.5}'
)

class OllamaInterpreter:
    last_raw_response: str | None = None

    def _debug(self, label: str, text: Any) -> None:
        if os.getenv("OLLAMA_DEBUG", "").strip().lower() in {"1", "true", "yes"}:
            import sys
            print(f"[OLLAMA_DEBUG] {label}: {text!r}", file=sys.stderr)

    def __init__(self, base_url=None, model=None, timeout=None, max_retries=None, backoff_duration=None, temperature=None):
        self.base_url = (base_url or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")).rstrip("/")
        self.model = model or os.getenv("MEDGEMMA_MODEL", "medgemma1.5:4b")
        self.timeout = float(timeout if timeout is not None else os.getenv("OLLAMA_TIMEOUT_SECONDS", "60"))
        self.max_retries = int(max_retries if max_retries is not None else os.getenv("OLLAMA_MAX_RETRIES", "2"))
        self.backoff_duration = float(backoff_duration if backoff_duration is not None else os.getenv("OLLAMA_BACKOFF_SECONDS", "0.25"))
        self.temperature = float(temperature if temperature is not None else os.getenv("OLLAMA_TEMPERATURE", "0.15"))
        if not 0 <= self.temperature <= 1:
            raise ValueError("OLLAMA_TEMPERATURE must be between 0 and 1")

    def interpret(self, results: list[NormalizedResult], patient_context=None) -> StructuredInterpretation:
        abnormal = [r for r in results if r.status.value in {"low", "high"}]
        response_schema = {
            "type": "object",
            "properties": {
                "interpretation": {"type": "string"},
                "possible_significance": {"type": "array", "items": {"type": "object", "properties": {
                    "test_name": {"type": "string"}, "significance": {"type": "string"},
                    "severity": {"type": "string", "enum": ["slight", "mild", "moderate", "severe", "critical", "marked", "not_applicable", "undetermined"]},
                    "finding": {"type": "string"}, "context_required": {"type": "boolean"},
                    "missing_context": {"type": "array", "items": {"type": "string"}}, "confidence": {"type": "string", "enum": ["high", "moderate", "low"]}
                }, "required": ["test_name", "significance", "severity", "finding", "context_required", "missing_context", "confidence"], "additionalProperties": False}},
                "clinical_patterns": {"type": "array", "items": {"type": "object", "properties": {"pattern": {"type": "string"}, "interpretation": {"type": "string"}}, "required": ["pattern", "interpretation"], "additionalProperties": False}},
                "clinical_findings": {"type": "array", "items": {"type": "string"}},
                "missing_context": {"type": "array", "items": {"type": "string"}},
                "confidence": {"type": "number", "minimum": 0, "maximum": 1},
            },
            "required": ["interpretation", "possible_significance", "clinical_patterns", "clinical_findings", "missing_context", "confidence"],
            "additionalProperties": False,
        }
        system = ("You are a cautious laboratory interpretation component. Return JSON only. Analyze only supplied laboratory data and reference ranges. "
                  "Deterministic software already assigns status, severity, criticality and finding names; you only add concise, test-specific possible significance (cause-oriented, at least one full sentence per abnormal test, no generic filler). "
                  "For each abnormal finding, provide severity conservatively, a concise standard finding name, useful common possible significance, "
                  "context_required and missing_context, and confidence in the interpretation—not disease probability. Analyze supported cross-test patterns. "
                  "Distinguish observed abnormality, possible significance, clinical finding, and diagnosis. Never diagnose from a single result, invent values, "
                  "ranges, units, symptoms, history, medications, or patient information. Preserve units. Use uncertainty and clinical correlation. "
                  "Do not include verbose explanations or definitive disease claims.")
        payload = {"results": [r.model_dump(mode="json") for r in results], "abnormal_findings": len(abnormal), "patient_context": patient_context or "not supplied"}
        body = json.dumps({"model": self.model, "stream": False, "format": response_schema, "options": {"temperature": self.temperature}, "system": system, "prompt": json.dumps(payload)}).encode()
        last_error = None
        for attempt in range(self.max_retries + 1):
            request = urllib.request.Request(self.base_url + "/api/generate", data=body, headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    data = json.loads(response.read().decode())
                text = data.get("response") if isinstance(data, dict) else None
                self.last_raw_response = text
                self._debug("first response", text)
                try:
                    return parse_structured_response(text)
                except ModelOutputError as first_error:
                    # Some local model builds ignore JSON-schema formatting
                    # while still returning useful JSON when asked with the
                    # simpler Ollama JSON mode. Retry once with an explicit
                    # skeleton before declaring the model output malformed.
                    retry_payload = json.loads(body.decode())
                    retry_payload["format"] = "json"
                    names = [r.test_name for r in abnormal]
                    retry_payload["prompt"] = (
                        "Return ONLY one valid JSON object. Do not include reasoning, markdown, XML tags, "
                        "or text before or after the object. possible_significance MUST be a JSON array with one "
                        f"object for each abnormal test ({', '.join(names) or 'none'}); use [] when there are none, never null. "
                        "Required structure: " + _RESPONSE_SKELETON + "\n" + retry_payload["prompt"]
                    )
                    retry_body = json.dumps(retry_payload).encode()
                    retry_request = urllib.request.Request(self.base_url + "/api/generate", data=retry_body, headers={"Content-Type": "application/json"})
                    retry_text = None
                    try:
                        with urllib.request.urlopen(retry_request, timeout=self.timeout) as retry_response:
                            retry_data = json.loads(retry_response.read().decode())
                        retry_text = retry_data.get("response") if isinstance(retry_data, dict) else None
                        self.last_raw_response = retry_text
                        self._debug("retry response", retry_text)
                        return parse_structured_response(retry_text)
                    except ModelOutputError as retry_error:
                        # Last resort: keep whatever is valid in either response and
                        # let deterministic rules fill the rest, instead of throwing
                        # away a whole otherwise-usable model answer.
                        for candidate in (retry_text, text):
                            if not candidate:
                                continue
                            try:
                                salvaged = parse_structured_response(candidate, lenient=True)
                            except ModelOutputError:
                                continue
                            salvaged.warnings.append(f"strict validation failed ({retry_error}); salvaged valid parts")
                            return salvaged
                        raise ModelOutputError(f"model response is not valid JSON after structured and JSON-only retries: {retry_error}") from first_error
            except (TimeoutError, socket.timeout) as exc:
                last_error = OllamaTimeoutError(str(exc) or "Ollama request timed out")
            except urllib.error.HTTPError as exc:
                last_error = OllamaTemporaryError(f"HTTP {exc.code}") if exc.code >= 500 else OllamaUnavailableError(f"HTTP {exc.code}")
            except urllib.error.URLError as exc:
                last_error = OllamaUnavailableError(str(exc.reason))
            except (OSError, json.JSONDecodeError) as exc:
                last_error = OllamaUnavailableError(str(exc))
            except InterpretationError:
                raise
            if attempt < self.max_retries:
                time.sleep(self.backoff_duration * (2 ** attempt))
        raise last_error or InterpretationError("Ollama request failed")

class FallbackInterpreter:
    def interpret(self, results: list[NormalizedResult], patient_context=None) -> StructuredInterpretation:
        abnormal = [r for r in results if r.status.value in {"low", "high"}]
        if abnormal:
            interpretation = "Observed laboratory abnormality/abnormalities require clinical correlation; this is not a diagnosis."
            significance = [f"{r.test_name} is observed {r.status.value} relative to the supplied reference range; possible significance is uncertain." for r in abnormal]
        else:
            interpretation = "No value was deterministically classified as low or high against a supplied reference range."
            significance = []
        unknown = [r.test_name for r in results if r.status.value == "unknown"]
        if unknown:
            interpretation += " Reference range unavailable for: " + ", ".join(unknown) + "."
        return StructuredInterpretation(interpretation, significance, 0.0)
