from __future__ import annotations
import math
from collections.abc import Mapping
from typing import Any
from pydantic import ValidationError
from .schemas import LabInput

class LabInputError(ValueError):
    pass


def _valid_scalar(value: Any) -> bool:
    if isinstance(value, bool) or value is None:
        return False
    if isinstance(value, (int, float)):
        return math.isfinite(float(value))
    if isinstance(value, str):
        return bool(value.strip())
    return False


def validate_result_value(name: str, value: Any) -> None:
    if _valid_scalar(value):
        return
    if isinstance(value, Mapping):
        candidate = value.get("value", value.get("result"))
        if not _valid_scalar(candidate):
            raise LabInputError(f"invalid laboratory result value for {name!r}")
        return
    raise LabInputError(f"invalid laboratory result for {name!r}")


def parse_lab_input(payload: LabInput | dict[str, Any]) -> LabInput:
    if isinstance(payload, LabInput):
        model = payload
    else:
        if not isinstance(payload, dict) or not isinstance(payload.get("tests"), dict):
            raise LabInputError("payload must contain tests as a dictionary")
        for name, value in payload["tests"].items():
            if not isinstance(name, str) or not name.strip():
                raise LabInputError("every test name must be a non-empty string")
            validate_result_value(name, value)
        try:
            model = LabInput.model_validate(payload)
        except ValidationError as exc:
            raise LabInputError(str(exc)) from exc
    if not model.tests:
        raise LabInputError("tests must contain at least one laboratory result")
    for name, value in model.tests.items():
        if not isinstance(name, str) or not name.strip():
            raise LabInputError(f"invalid test name for {name!r}")
        validate_result_value(name, value)
    return model


def normalize_test_name(name: str) -> str:
    return " ".join(name.strip().casefold().replace("_", " ").replace("-", " ").split())
