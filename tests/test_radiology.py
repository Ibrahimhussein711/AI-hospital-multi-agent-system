from __future__ import annotations

from app.agents.radiology.agent import RadiologyAgent
from app.models.medgemma import (
    DemoMedGemmaClient,
    MedGemmaClient,
    MedGemmaUnavailableError,
    build_radiology_vision_client,
)
from app.schemas.common import AgentStatus

TINY_PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010802000000907753de"
    "0000000c49444154789c63f8cfc0000003010100c9fe92ef0000000049454e44ae426082"
)


def make_agent() -> RadiologyAgent:
    return RadiologyAgent(DemoMedGemmaClient())


def test_demo_mode_never_builds_an_ollama_vision_client(settings):
    # Regression: demo mode must stay offline even when a real agent backend
    # (e.g. groq) is configured in .env.
    demo_settings = settings.model_copy(update={"demo_mode": True, "medgemma_backend": "groq"})
    assert build_radiology_vision_client(demo_settings) is None


def test_real_mode_builds_the_ollama_vision_client(settings):
    real_settings = settings.model_copy(update={"demo_mode": False, "medgemma_backend": "groq"})
    client = build_radiology_vision_client(real_settings)
    assert client is not None
    assert client.name == "medgemma-ollama"


def test_no_imaging_ordered_is_success():
    agent = make_agent()
    result = agent.run({"patient_data": {"has_imaging": False}})
    assert result.status == AgentStatus.SUCCESS
    assert result.data["image_present"] is False


def test_valid_image_produces_structured_findings():
    agent = make_agent()
    result = agent.run({
        "patient_data": {"has_imaging": True, "imaging_modality": "X-ray", "symptoms": ["cough"]},
        "image_bytes": TINY_PNG,
        "image_content_type": "image/png",
    })
    assert result.status == AgentStatus.SUCCESS
    assert result.data["image_present"] is True
    assert result.data["modality"] == "X-ray"
    assert isinstance(result.data["findings"], list)
    assert result.data["findings"]
    assert "pending qualified model configuration" in result.data["impression"].lower()
    assert result.data["confidence"] > 0


def test_empty_image_is_rejected():
    agent = make_agent()
    result = agent.run({
        "patient_data": {"has_imaging": True, "imaging_modality": "X-ray"},
        "image_bytes": b"",
        "image_content_type": "image/png",
    })
    assert result.status == AgentStatus.ERROR


def test_unsupported_content_type_is_rejected():
    agent = make_agent()
    result = agent.run({
        "patient_data": {"has_imaging": True, "imaging_modality": "X-ray"},
        "image_bytes": TINY_PNG,
        "image_content_type": "application/pdf",
    })
    assert result.status == AgentStatus.ERROR
    assert result.errors[0].code == "UNSUPPORTED_MEDIA_TYPE"


def test_oversized_image_is_rejected():
    agent = make_agent()
    big_bytes = b"0" * (11 * 1024 * 1024)
    result = agent.run({
        "patient_data": {"has_imaging": True, "imaging_modality": "X-ray"},
        "image_bytes": big_bytes,
        "image_content_type": "image/png",
    })
    assert result.status == AgentStatus.ERROR
    assert result.errors[0].code == "PAYLOAD_TOO_LARGE"


def test_mismatched_content_type_is_rejected():
    agent = make_agent()
    result = agent.run({
        "patient_data": {"has_imaging": True, "imaging_modality": "chest_xray"},
        "image_bytes": TINY_PNG,
        "image_content_type": "image/jpeg",
    })
    assert result.status == AgentStatus.ERROR
    assert result.errors[0].code == "UNSUPPORTED_MEDIA_TYPE"


class _FakeVisionClient(MedGemmaClient):
    name = "fake-vision"
    supports_vision = True

    def __init__(self):
        self.received_bytes = None

    def generate(self, prompt: str, *, max_tokens: int = 512, temperature: float = 0.2) -> str:
        raise AssertionError("Should use generate_with_image when vision is supported")

    def generate_with_image(self, prompt: str, image_bytes: bytes, *, max_tokens: int = 512, temperature: float = 0.2) -> str:
        self.received_bytes = image_bytes
        return '{"findings": ["Clear lung fields", "Normal cardiac silhouette"], "impression": "No acute cardiopulmonary abnormality seen.", "confidence": 0.85}'


def test_vision_client_receives_image_bytes():
    vision = _FakeVisionClient()
    agent = RadiologyAgent(DemoMedGemmaClient(), vision_client=vision)
    result = agent.run({
        "patient_data": {"has_imaging": True, "imaging_modality": "chest_xray", "symptoms": ["cough"]},
        "image_bytes": TINY_PNG,
        "image_content_type": "image/png",
    })
    assert result.status == AgentStatus.SUCCESS
    assert vision.received_bytes == TINY_PNG
    assert result.data["findings"] == ["Clear lung fields", "Normal cardiac silhouette"]
    assert result.data["confidence"] == 0.85
    assert result.model_used == "fake-vision"


class _UnavailableVisionClient(MedGemmaClient):
    name = "down-vision"
    supports_vision = True

    def generate(self, prompt: str, *, max_tokens: int = 512, temperature: float = 0.2) -> str:
        raise MedGemmaUnavailableError("offline")

    def generate_with_image(self, prompt: str, image_bytes: bytes, *, max_tokens: int = 512, temperature: float = 0.2) -> str:
        raise MedGemmaUnavailableError("offline")


def test_vision_client_unavailable_falls_back_gracefully():
    agent = RadiologyAgent(DemoMedGemmaClient(), vision_client=_UnavailableVisionClient())
    result = agent.run({
        "patient_data": {"has_imaging": True, "imaging_modality": "chest_xray"},
        "image_bytes": TINY_PNG,
        "image_content_type": "image/png",
    })
    assert result.status == AgentStatus.SUCCESS
    assert result.data["image_present"] is True
    assert result.model_used == "medgemma-demo-heuristic"
