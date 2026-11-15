from __future__ import annotations

import pytest

from app.config import get_settings
from schemas.patient import ImagingData, LabData, PatientData, VitalSigns


@pytest.fixture(autouse=True)
def _isolated_env(monkeypatch, tmp_path):
    """Force every test onto the demo backends and an isolated, temporary
    Qdrant store, regardless of the developer's local .env file."""
    monkeypatch.setenv("DEMO_MODE", "true")
    monkeypatch.setenv("MEDGEMMA_BACKEND", "demo")
    monkeypatch.setenv("EMBEDDING_BACKEND", "demo")
    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setenv("QDRANT_URL", "")
    monkeypatch.setenv("QDRANT_LOCAL_PATH", str(tmp_path / "qdrant_test"))
    monkeypatch.setenv("QDRANT_COLLECTION", "test_collection")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def settings():
    return get_settings()


@pytest.fixture
def patient_full() -> PatientData:
    """Symptoms + Lab + X-ray (Test 1 / Case A)."""
    return PatientData(
        patient_id="p1",
        symptoms="chest pain, shortness of breath",
        vital_signs=VitalSigns(heart_rate=100),
        lab_data=LabData(tests={"wbc": 14.2, "troponin": 0.09}),
        imaging_data=ImagingData(image_reference="test/xray.png"),
    )


@pytest.fixture
def patient_no_xray() -> PatientData:
    """Symptoms + Lab, no X-ray (Test 2 / Case B)."""
    return PatientData(
        patient_id="p2",
        symptoms="chest pain",
        lab_data=LabData(tests={"wbc": 9.0}),
        imaging_data=None,
    )


@pytest.fixture
def patient_symptoms_only() -> PatientData:
    """Symptoms only (Test 3 / Case C)."""
    return PatientData(
        patient_id="p3",
        symptoms="mild headache",
        lab_data=None,
        imaging_data=None,
    )
