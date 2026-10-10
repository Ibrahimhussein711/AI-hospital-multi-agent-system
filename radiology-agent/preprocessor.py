"""Optional X-ray preprocessing (edge detection). Saves the result to a file."""

import argparse
from pathlib import Path

import cv2


def preprocess_xray(image_path: str | Path):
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
    cv2.imwrite(str(args.out), edges)
    print(f"Saved: {args.out}")


if __name__ == "__main__":
    main()