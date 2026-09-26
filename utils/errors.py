"""Custom exceptions for the orchestration layer."""

from __future__ import annotations


class InvalidAgentOutputError(Exception):
    """Raised internally when an Agent's return value does not validate
    against its declared `*Output` Pydantic schema."""


class CriticalAgentFailure(Exception):
    """Raised internally to signal that a failure is severe enough that the
    workflow cannot safely continue (e.g. Triage itself failing)."""
