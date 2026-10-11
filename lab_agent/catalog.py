from __future__ import annotations

from dataclasses import dataclass

from .knowledge import all_profiles, get_profile
from .parser import normalize_test_name


@dataclass(frozen=True)
class TestDefinition:
    canonical_name: str
    category: str
    aliases: tuple[str, ...] = ()
    units: tuple[str, ...] = ()


def recognize_test(name: str) -> TestDefinition | None:
    """Return metadata when recognized; never rejects an unfamiliar test."""
    profile = get_profile(name)
    if profile is None:
        return None
    units = tuple(filter(None, ([profile.unit] if profile.unit else []) + [u for u, _ in profile.alt_units]))
    return TestDefinition(profile.name, profile.category, profile.aliases, units)


def canonical_test_name(name: str) -> str:
    profile = get_profile(name)
    return profile.name if profile else normalize_test_name(name)


def known_tests() -> list[str]:
    return sorted(p.name for p in all_profiles())
