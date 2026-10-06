from __future__ import annotations
from typing import Optional
from pydantic import BaseModel
from .parser import normalize_test_name

class ApprovedReferenceRange(BaseModel):
    source_name: str
    source_version: str
    test_name: str
    unit: Optional[str] = None
    lower_bound: Optional[float] = None
    upper_bound: Optional[float] = None
    applicable_population: Optional[str] = None
    provenance: str = ""

class ReferenceDataResolver:
    """Resolves only explicitly supplied, approved ranges; never invents defaults."""
    def __init__(self, ranges: list[ApprovedReferenceRange] | None = None):
        self._ranges = {normalize_test_name(r.test_name): r for r in (ranges or [])}

    def resolve(self, test_name: str, unit: str | None = None) -> ApprovedReferenceRange | None:
        item = self._ranges.get(normalize_test_name(test_name))
        if item is None:
            return None
        if item.unit and unit and item.unit != unit:
            return None
        return item
