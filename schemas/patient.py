"""
Patient input schema.

This is the data the Coordinator receives when a case enters the system
(report section 9/11: "بيانات المريض األولية (أعراض، تحاليل، صور، تاريخ مرضي)").

Only fields that are ACTUALLY AVAILABLE should be filled in. The Coordinator
uses the presence/absence of these fields to decide which Agents to call
(report section 10/11: conditional routing based on available data).
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class VitalSigns(BaseModel):
    """Optional vital signs, used by Triage if available."""

    heart_rate: Optional[float] = None
    blood_pressure_systolic: Optional[float] = None
    blood_pressure_diastolic: Optional[float] = None
    temperature_c: Optional[float] = None
    respiratory_rate: Optional[float] = None
    oxygen_saturation: Optional[float] = None


class LabData(BaseModel):
    """Structured lab input (report: 'بيانات رقمية هيكلية من نتائج التحاليل').

    Presence of this object (non-None) on PatientData is what the Coordinator
    uses to decide whether to call the Laboratory Agent.
    """

    tests: dict[str, float] = Field(
        default_factory=dict,
        description="e.g. {'wbc': 14.2, 'troponin': 0.8}",
    )


class ImagingData(BaseModel):
    """Structured imaging input (report: 'صورة طبية بصيغة قياسية').

    Presence of this object is what the Coordinator uses to decide whether to
    call the Radiology Agent. We deliberately do NOT store raw image bytes in
    the shared state (state should stay lightweight and serializable); we
    store a reference/URI instead. The real Radiology Agent is responsible
    for resolving this reference to actual pixel data.
    """

    image_reference: str = Field(
        ..., description="Path, URL, or storage key for the image. Not raw bytes."
    )
    modality: str = Field(default="x-ray", description="e.g. x-ray, ct, mri")


class PatientData(BaseModel):
    """Top-level input to the whole workflow (`run_patient_workflow`)."""

    patient_id: str
    symptoms: str = Field(..., description="Free-text chief complaint / symptoms.")
    medical_history: Optional[str] = None
    vital_signs: Optional[VitalSigns] = None
    lab_data: Optional[LabData] = None
    imaging_data: Optional[ImagingData] = None
