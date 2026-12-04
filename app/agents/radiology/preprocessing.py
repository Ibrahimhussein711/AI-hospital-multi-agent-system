from __future__ import annotations

import io
from dataclasses import dataclass

SUPPORTED_CONTENT_TYPES = {"image/png", "image/jpeg", "image/jpg", "image/jfif", "image/dicom", "application/dicom"}
MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB

_FORMAT_CONTENT_TYPES: dict[str, set[str]] = {
    "JPEG": {"image/jpeg", "image/jpg", "image/jfif"},
    "PNG": {"image/png"},
}


class ImageValidationError(ValueError):
    """Raised when image bytes are invalid or unsupported."""


@dataclass(frozen=True)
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

    normalized_ct = (
        content_type.split(";", maxsplit=1)[0].strip().lower()
        if content_type
        else None
    )
    if normalized_ct and normalized_ct not in SUPPORTED_CONTENT_TYPES:
        raise ImageValidationError(f"Unsupported image content type: {normalized_ct}")

    if normalized_ct in {"image/dicom", "application/dicom"}:
        return ValidatedImage(width=None, height=None, format="DICOM", size_bytes=len(image_bytes))

    width = height = fmt = None
    try:
        from PIL import Image, UnidentifiedImageError

        with Image.open(io.BytesIO(image_bytes)) as img:
            fmt = img.format
            width, height = img.size
            img.verify()
    except ImportError:
        pass
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ImageValidationError(f"Could not read image: {exc}") from exc

    if fmt is not None:
        expected_cts = _FORMAT_CONTENT_TYPES.get(fmt)
        if expected_cts is None:
            raise ImageValidationError(f"Unsupported image format: {fmt}")
        if normalized_ct and normalized_ct not in expected_cts:
            raise ImageValidationError(
                f"Image content type {normalized_ct} does not match the detected {fmt} format."
            )

    return ValidatedImage(width=width, height=height, format=fmt, size_bytes=len(image_bytes))


def preprocess(image_bytes: bytes, max_dim: int = 896) -> bytes:
    """Downscale oversized images to MedGemma's native 896px vision resolution."""
    try:
        from PIL import Image

        with Image.open(io.BytesIO(image_bytes)) as img:
            if max(img.size) <= max_dim:
                return image_bytes
            resized = img.copy()
            resized.thumbnail((max_dim, max_dim))
            if resized.mode not in ("RGB", "L"):
                resized = resized.convert("RGB")
            buf = io.BytesIO()
            fmt = "PNG" if img.format == "PNG" else "JPEG"
            resized.save(buf, format=fmt, quality=90)
            return buf.getvalue()
    except Exception:
        return image_bytes
