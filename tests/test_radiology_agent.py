import sys
import unittest
from pathlib import Path
from unittest.mock import patch


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "radiology-agent"))

from agent import RadiologyAgent
from config import Settings
from preprocessor import ImageValidationError, validate_image


SAMPLE_IMAGE = PROJECT_ROOT / "images.jfif"


class RadiologyAgentTests(unittest.TestCase):
    def setUp(self) -> None:
        settings = Settings(_env_file=None)
        self.settings_patcher = patch(
            "preprocessor.get_settings", return_value=settings
        )
        self.settings_patcher.start()

    def tearDown(self) -> None:
        self.settings_patcher.stop()

    def test_run_sends_image_bytes_and_returns_validated_result(self) -> None:
        image_bytes = SAMPLE_IMAGE.read_bytes()
        seen: dict[str, object] = {}

        def generate_response(prompt: str, *, image_bytes: bytes) -> str:
            seen["prompt"] = prompt
            seen["image_bytes"] = image_bytes
            return (
                '{"findings":["Example observation"],'
                '"impression":"Requires clinician review.","confidence":0.4}'
            )

        result = RadiologyAgent(generate_response).run(
            {
                "patient_data": {
                    "has_imaging": True,
                    "imaging_modality": "x-ray",
                    "symptoms": "Persistent cough",
                },
                "image_bytes": image_bytes,
                "image_content_type": "image/jpeg",
            }
        )

        self.assertEqual(seen["image_bytes"], image_bytes)
        self.assertIn("Persistent cough", str(seen["prompt"]))
        self.assertEqual(result.modality, "x-ray")
        self.assertTrue(result.image_present)
        self.assertEqual(result.findings, ["Example observation"])

    def test_run_rejects_invalid_model_json(self) -> None:
        agent = RadiologyAgent(lambda *_args, **_kwargs: "not JSON")

        with self.assertRaisesRegex(ValueError, "valid JSON"):
            agent.run(
                {
                    "patient_data": {"has_imaging": True},
                    "image_bytes": SAMPLE_IMAGE.read_bytes(),
                }
            )

    def test_validate_image_rejects_content_type_mismatch(self) -> None:
        with self.assertRaises(ImageValidationError):
            validate_image(SAMPLE_IMAGE.read_bytes(), "image/png")

    def test_run_without_imaging_does_not_call_model(self) -> None:
        def unexpected_call(*_args: object, **_kwargs: object) -> str:
            self.fail("The model should not be called when no image is provided.")

        result = RadiologyAgent(unexpected_call).run(
            {"patient_data": {"has_imaging": False, "imaging_modality": "x-ray"}}
        )

        self.assertFalse(result.image_present)
        self.assertEqual(result.findings, [])


if __name__ == "__main__":
    unittest.main()
