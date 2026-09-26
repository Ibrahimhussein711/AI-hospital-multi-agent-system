"""
Central place for orchestration-layer configuration.

Kept intentionally tiny for the MVP (report: avoid unnecessary complexity).
Real Agents will likely need their own config (model names, API keys, Qdrant
URL, etc.) -- that belongs in each Agent's own module/package, not here.
This file only holds settings the Coordinator itself needs.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class OrchestratorSettings:
    # If True, an Agent failure that is NOT on a required path allows the
    # workflow to continue (Step 9: "If the workflow can safely continue
    # after an Agent failure, allow it to continue").
    continue_on_non_critical_failure: bool = True

    # Triage is always required to run per the report ("أول Agent يُستدعى").
    # If Triage itself fails, the workflow cannot safely continue.
    triage_is_critical: bool = True


DEFAULT_SETTINGS = OrchestratorSettings()
