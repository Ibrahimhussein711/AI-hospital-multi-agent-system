# 07 · Radiology Pipeline

## 1. Overview (`app/agents/radiology/`)
`RadiologyAgent` (`agent.py`) processes optional diagnostic imaging (`has_imaging=True` + `image_bytes`). When no imaging is provided, it returns a valid non-error `AgentResult` (`image_present=False`).

## 2. Validation & Preprocessing (`preprocessing.py`)
`validate_image(image_bytes, content_type)` enforces:
- Non-empty payload and `MAX_IMAGE_BYTES = 10 MB`.
- `SUPPORTED_CONTENT_TYPES`: `image/png`, `image/jpeg`, `image/jpg`, `image/jfif`, `image/dicom`, `application/dicom`.
- Deep Pillow `image.verify()` check and strict verification that `content_type` matches the detected `PNG`/`JPEG` format.

`preprocess(image_bytes, max_dim=896)` downscales images larger than `896px` (MedGemma's native SigLIP vision resolution) while preserving aspect ratio.

## 3. Model Execution & Fallback (`app/models/medgemma.py`)
- **Live Mode (`DEMO_MODE=false`)**: `build_radiology_vision_client()` creates an `OllamaMedGemmaClient` targeting `OLLAMA_RADIOLOGY_MODEL` (`medgemma:4b`) at `OLLAMA_BASE_URL` (`http://host.docker.internal:11434` in Docker) with `medgemma_vision_timeout_seconds=240.0` and `keep_alive="30m"`. `generate_with_image()` sends base64-encoded image bytes to Ollama `/api/chat` (`max_tokens=300`) and extracts JSON `{"findings": [...], "impression": "...", "confidence": ...}`.
- **Demo / Offline Fallback**: If `DEMO_MODE=true` or Ollama is unreachable, `RadiologyAgent` falls back cleanly to metadata-only / deterministic output and records `model_used` transparently.
- **Note**: No separate CNN/CV classifier (e.g. DenseNet/TorchXRayVision) is used; pixel inference is performed by the multimodal `medgemma:4b` VLM.
