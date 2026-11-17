from __future__ import annotations

import re
from typing import Any

from app.agents.base import BaseAgent
from app.agents.lab.prompts import build_lab_prompt
from app.agents.lab.schemas import LabFinding, LabResult, LabStatus
from app.models.medgemma import MedGemmaClient, MedGemmaUnavailableError
from app.schemas.common import AgentResult, ErrorCode, now

# A small reference-range table used when a test is not accompanied by its
# own reference_range (docs/lab.md). Kept intentionally small/illustrative;
# a production system would source this from a validated clinical database.
DEFAULT_REFERENCE_RANGES: dict[str, tuple[float, float, str]] = {
    "hemoglobin": (13.5, 17.5, "g/dL"),
    "wbc": (4.0, 11.0, "10^3/uL"),
    "platelets": (150.0, 450.0, "10^3/uL"),
    "sodium": (135.0, 145.0, "mmol/L"),
    "potassium": (3.5, 5.1, "mmol/L"),
    "creatinine": (0.6, 1.3, "mg/dL"),
    "glucose": (70.0, 140.0, "mg/dL"),
    "crp": (0.0, 10.0, "mg/L"),
    "troponin": (0.0, 0.04, "ng/mL"),
    "ckmb": (0.0, 6.3, "ng/mL"),
    "ddimer": (0.0, 500.0, "ng/mL FEU"),
    "lactate": (0.5, 2.0, "mmol/L"),
}

# Preset/UI and common lab names normalize to these canonical keys.
_TEST_NAME_ALIASES: dict[str, str] = {
    "troponini": "troponin",
    "troponint": "troponin",
    "hstroponin": "troponin",
    "hstroponini": "troponin",
    "hstroponint": "troponin",
    "ckmb": "ckmb",
    "ddimer": "ddimer",
    "lactate": "lactate",
    "serumlactate": "lactate",
}


def _normalize_test_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", name.strip().lower())


def _canonical_test_name(name: str) -> str:
    normalized = _normalize_test_name(name)
    return _TEST_NAME_ALIASES.get(normalized, normalized)


def _parse_range(range_str: str | None) -> tuple[float, float] | None:
    if not range_str:
        return None
    match = re.match(r"\s*(-?\d+(\.\d+)?)\s*-\s*(-?\d+(\.\d+)?)\s*", range_str)
    if not match:
        return None
    return float(match.group(1)), float(match.group(3))


class LabAgent(BaseAgent):
    name = "lab"

    def __init__(self, medgemma_client: MedGemmaClient, max_retries: int = 2, retry_backoff_seconds: float = 0.5):
        self._client = medgemma_client
        self.max_retries = max_retries
        self.retry_backoff_seconds = retry_backoff_seconds

    def _run(self, payload: dict[str, Any]) -> AgentResult:
        started = now()
        patient_data = payload.get("patient_data") or {}
        lab_inputs: list[dict[str, Any]] = patient_data.get("lab_results") or []

        if not lab_inputs:
            # Lab findings are optional for a given case; this is a
            # legitimate "nothing to do" outcome, not an error.
            return AgentResult.ok(
                self.name,
                LabResult(findings=[], abnormal_count=0,
                          interpretation="No laboratory results were provided.", confidence=1.0).model_dump(mode="json"),
                model_used="rule-based (no model call needed)",
                started_at=started,
            )

        findings: list[LabFinding] = []
        for entry in lab_inputs:
            test_raw = entry.get("test")
            if not test_raw:
                continue
            key = _canonical_test_name(test_raw)
            value = entry.get("value")
            unit = entry.get("unit")
            range_str = entry.get("reference_range")
            parsed_range = _parse_range(range_str)

            if parsed_range is None and key in DEFAULT_REFERENCE_RANGES:
                low, high, default_unit = DEFAULT_REFERENCE_RANGES[key]
                unit = unit or default_unit
            elif parsed_range is not None:
                low, high = parsed_range
            else:
                low = high = None

            if value is None:
                status = LabStatus.UNKNOWN
            elif low is None or high is None:
                status = LabStatus.UNKNOWN
            elif value < low:
                status = LabStatus.LOW
            elif value > high:
                status = LabStatus.HIGH
            else:
                status = LabStatus.NORMAL

            findings.append(LabFinding(test=test_raw, value=value, unit=unit, status=status))

        abnormal = [f for f in findings if f.status in (LabStatus.HIGH, LabStatus.LOW)]

        interpretation = "All provided lab values are within normal limits or could not be classified."
        confidence = 0.65
        model_used = "rule-based (no abnormal findings — model call skipped)"

        if abnormal:
            prompt = build_lab_prompt(
                abnormal_tests=[f"{f.test} ({f.status.value}, {f.value}{f.unit or ''})" for f in abnormal],
                patient_context={"symptoms": patient_data.get("symptoms", [])},
            )
            try:
                raw = self._client.generate_json(prompt)
                interpretation = raw.get("interpretation", interpretation)
                significances = raw.get("possible_significance", [])
                confidence = float(raw.get("confidence", confidence))
                for finding, sig in zip(abnormal, significances):
                    finding.possible_significance = sig
                model_used = self._client.name
            except MedGemmaUnavailableError as exc:
                return AgentResult.fail(self.name, ErrorCode.MODEL_UNAVAILABLE, str(exc), recoverable=True, started_at=started)
            except ValueError as exc:
                return AgentResult.fail(self.name, ErrorCode.MALFORMED_MODEL_OUTPUT, str(exc), started_at=started)

        result = LabResult(
            findings=findings,
            abnormal_count=len(abnormal),
            interpretation=interpretation,
            confidence=confidence,
        )
        return AgentResult.ok(self.name, result.model_dump(mode="json"), model_used=model_used, started_at=started)
