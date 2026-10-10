"""Run a MedGemma analysis through the local Ollama service."""

import argparse
from pathlib import Path

from model import generate_response


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze an X-ray with MedGemma.")
    parser.add_argument("--image", type=Path, help="Path to the image to analyze.")
    parser.add_argument("--prompt", help="Prompt to send to MedGemma.")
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
        result = generate_response(prompt, image_path=image_path)
    except (ConnectionError, RuntimeError) as exc:
        raise SystemExit(str(exc)) from exc

    print(result)


if __name__ == "__main__":
    main()