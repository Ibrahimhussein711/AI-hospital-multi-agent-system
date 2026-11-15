"""
Re-exported here so `app/graph/` is self-contained per the original suggested
repository structure, while the actual TypedDict + reducers live in
`app/schemas/clinical_state.py` next to the rest of the Pydantic contracts —
avoiding two competing definitions of the same shared state.
"""

from app.schemas.clinical_state import ClinicalState, PatientInput, new_state

__all__ = ["ClinicalState", "PatientInput", "new_state"]
