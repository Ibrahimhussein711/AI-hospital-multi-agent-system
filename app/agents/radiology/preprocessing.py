from __future__ import annotations

from dataclasses import dataclass

SUPPORTED_CONTENT_TYPES = {"image/png", "image/jpeg", "image/jpg", "image/dicom", "application/dicom"}
MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB


class ImageValidationError(ValueError):
    pass


@dataclass
class ValidatedImage:
    width: int | None
    height: int | None
    format: str | None
    size_bytes: int


def validate_image(image_bytes: bytes, content_type: str | None) -> ValidatedImage:
    if not image_bytes:
        raise ImageValidationError("Image file is empty.")
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise ImageValidationError(f"Image exceeds maximum size of {MAX_IMAGE_BYTES} bytes.")
    if content_type and content_type.lower() not in SUPPORTED_CONTENT_TYPES:
        raise ImageValidationError(f"Unsupported image content type: {content_type}")

    width = height = fmt = None
    try:
        from PIL import Image, UnidentifiedImageError
        import io

        with Image.open(io.BytesIO(image_bytes)) as img:
            width, height = img.size
            fmt = img.format
    except ImportError:
        # Pillow not installed — skip deep validation, rely on size/type checks above.
        pass
    except Exception as exc:  # pragma: no cover - depends on optional PIL
        raise ImageValidationError(f"Could not read image: {exc}") from exc

    return ValidatedImage(width=width, height=height, format=fmt, size_bytes=len(image_bytes))


def preprocess(image_bytes: bytes) -> bytes:
    """Placeholder for real preprocessing (resize/normalize/DICOM windowing).

    Kept as a separate function per docs/radiology.md so the chosen model's
    exact preprocessing requirements can be dropped in here without touching
    validation or agent orchestration logic.
    """
    return image_bytes
