from __future__ import annotations
import math
from typing import Any
from pydantic import ValidationError
from .schemas import LabInput

class LabInputError(ValueError):
    pass

def parse_lab_input(payload: LabInput | dict[str, Any]) -> LabInput:
    if isinstance(payload, LabInput):
        model = payload
    else:
        if not isinstance(payload, dict) or not isinstance(payload.get("tests"), dict):
            raise LabInputError("payload must contain tests as a dictionary")
        for name, value in payload["tests"].items():
            if not isinstance(name, str) or not name.strip():
                raise LabInputError("every test name must be a non-empty string")
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                raise LabInputError(f"invalid numeric value for {name!r}")
        try:
            model = LabInput.model_validate(payload)
        except ValidationError as exc:
            raise LabInputError(str(exc)) from exc
    if not model.tests:
        raise LabInputError("tests must contain at least one laboratory result")
    for name, value in model.tests.items():
        if not isinstance(name, str) or not name.strip() or isinstance(value, bool) or not math.isfinite(value):
            raise LabInputError(f"invalid laboratory result for {name!r}")
    return model

def normalize_test_name(name: str) -> str:
    return " ".join(name.strip().casefold().replace("_", " ").replace("-", " ").split())
