"""Run a MedGemma analysis through the local Ollama service."""

import argparse
import mimetypes
from pathlib import Path

from agent import RadiologyAgent


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze an X-ray with MedGemma.")
    parser.add_argument("--image", type=Path, help="Path to the image to analyze.")
    parser.add_argument("--prompt", help="Prompt to send to MedGemma.")
    parser.add_argument(
        "--modality",
        default="unspecified",
        help="Imaging modality (for example: x-ray, CT, or MRI).",
    )
    args = parser.parse_args()

    image_path = args.image or Path(
        input("Enter image path: ").strip().strip('"')
    ).expanduser()
    prompt = args.prompt or input("Enter prompt: ").strip()

    if not image_path.is_file():
        raise SystemExit(f"Image file not found: {image_path}")
    if not prompt:
        raise SystemExit("Prompt cannot be empty.")

    try:
        image_bytes = image_path.read_bytes()
        result = RadiologyAgent().run(
            {
                "patient_data": {
                    "has_imaging": True,
                    "imaging_modality": args.modality,
                    "symptoms": prompt,
                },
                "image_bytes": image_bytes,
                "image_content_type": mimetypes.guess_type(image_path.name)[0],
            }
        )
    except (OSError, RuntimeError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc

    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    main()