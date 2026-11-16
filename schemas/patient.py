from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field


class VitalSigns(BaseModel):
    heart_rate: Optional[float] = None
    blood_pressure_systolic: Optional[float] = None
    blood_pressure_diastolic: Optional[float] = None
    temperature_c: Optional[float] = None
    respiratory_rate: Optional[float] = None
    oxygen_saturation: Optional[float] = None


class LabData(BaseModel):
    tests: dict[str, float] = Field(default_factory=dict)


class ImagingData(BaseModel):
    image_reference: str = Field(...)
    modality: str = Field(default="x-ray")


class PatientData(BaseModel):
    patient_id: str
    symptoms: str
    medical_history: Optional[str] = None
    vital_signs: Optional[VitalSigns] = None
    lab_data: Optional[LabData] = None
    imaging_data: Optional[ImagingData] = None
