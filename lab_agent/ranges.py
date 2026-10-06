from __future__ import annotations
import re
from typing import Any
from .schemas import Abnormality

_RANGE = re.compile(r"^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*(?:-|–|—|to)\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*$", re.I)

def parse_reference_range(value: Any) -> tuple[float | None, float | None, str]:
    if value is None or value == "":
        return None, None, "unavailable"
    if isinstance(value, dict):
        low, high = value.get("lower", value.get("min")), value.get("upper", value.get("max"))
        try:
            low = None if low is None else float(low)
            high = None if high is None else float(high)
        except (TypeError, ValueError) as exc:
            raise ValueError("reference bounds must be numeric") from exc
        if low is None and high is None:
            return None, None, "unavailable"
        if low is not None and high is not None and low > high:
            raise ValueError("lower bound exceeds upper bound")
        return low, high, str(value.get("label", f"{low} - {high}"))
    text = str(value).strip()
    match = _RANGE.match(text)
    if not match:
        raise ValueError(f"invalid reference range format: {value!r}")
    low, high = float(match.group(1)), float(match.group(2))
    if low > high:
        raise ValueError("lower bound exceeds upper bound")
    return low, high, text

def classify(value: float, lower: float | None, upper: float | None) -> Abnormality:
    if lower is None and upper is None:
        return Abnormality.UNKNOWN
    if lower is not None and value < lower:
        return Abnormality.LOW
    if upper is not None and value > upper:
        return Abnormality.HIGH
    return Abnormality.NORMAL
