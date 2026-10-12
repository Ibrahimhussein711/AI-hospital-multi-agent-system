from __future__ import annotations

import argparse
import io
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError

from config import get_settings


class ImageValidationError(ValueError):
    """Raised when image bytes are invalid or unsupported."""


@dataclass(frozen=True)
class ValidatedImage:
    width: int
    height: int
    format: str
    size_bytes: int


_FORMAT_CONTENT_TYPES = {
    "JPEG": {"image/jpeg", "image/jpg"},
    "PNG": {"image/png"},
}


def validate_image(
    image_bytes: bytes, content_type: str | None = None
) -> ValidatedImage:
    settings = get_settings()
    if not image_bytes:
        raise ImageValidationError("Image file is empty.")
    if len(image_bytes) > settings.MAX_IMAGE_BYTES:
        raise ImageValidationError(
            f"Image exceeds the maximum size of {settings.MAX_IMAGE_BYTES} bytes."
        )

    normalized_content_type = (
        content_type.split(";", maxsplit=1)[0].strip().lower()
        if content_type
        else None
    )
    if (
        normalized_content_type
        and normalized_content_type not in settings.SUPPORTED_CONTENT_TYPES
    ):
        raise ImageValidationError(
            f"Unsupported image content type: {normalized_content_type}"
        )

    try:
        with Image.open(io.BytesIO(image_bytes)) as image:
            image_format = image.format
            width, height = image.size
            image.verify()
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ImageValidationError(f"Could not read image: {exc}") from exc

    supported_content_types = _FORMAT_CONTENT_TYPES.get(image_format or "")
    if supported_content_types is None:
        raise ImageValidationError(f"Unsupported image format: {image_format}")
    if not supported_content_types.intersection(settings.SUPPORTED_CONTENT_TYPES):
        raise ImageValidationError(f"Unsupported image format: {image_format}")
    if (
        normalized_content_type
        and normalized_content_type not in supported_content_types
    ):
        raise ImageValidationError(
            f"Image content type {normalized_content_type} does not match "
            f"the detected {image_format} format."
        )

    return ValidatedImage(
        width=width,
        height=height,
        format=image_format,
        size_bytes=len(image_bytes),
    )


def preprocess_xray(image_path: str | Path) -> np.ndarray:
    image = cv2.imread(str(image_path))
    if image is None:
        raise ValueError(f"Could not read image: {image_path}")

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    return cv2.Canny(blurred, 100, 200)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("image", type=Path)
    parser.add_argument("--out", type=Path, default=Path("edges.png"))
    args = parser.parse_args()

    edges = preprocess_xray(args.image)
    if not cv2.imwrite(str(args.out), edges):
        raise OSError(f"Could not write preprocessed image: {args.out}")
    print(f"Saved: {args.out}")

