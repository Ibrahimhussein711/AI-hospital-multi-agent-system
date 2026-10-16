from pathlib import Path

import pymupdf


def order_page_blocks(blocks: list, page_width: float) -> tuple[list, str]:
    """
    Order text blocks for single-column or two-column pages.

    Preserve all text blocks without deleting medical content.
    """
    midpoint = page_width / 2
    tolerance = 0.0

    def is_left(block):
        return block[2] < midpoint - tolerance

    def is_right(block):
        return (
            block[0] > midpoint - tolerance
            and block[0] < page_width * 0.90
        )

    left = [b for b in blocks if is_left(b)]
    right = [b for b in blocks if is_right(b)]

    # Require enough meaningful text to confirm two columns.
    left_count = sum(len(b[4].strip()) > 40 for b in left)
    right_count = sum(len(b[4].strip()) > 40 for b in right)

    if left_count < 2 or right_count < 2:
        return sorted(blocks, key=lambda b: (b[1], b[0])), "single_column"

    # Wide blocks can separate full-width sections.
    spanning = [
        b for b in blocks
        if (
            b[0] < midpoint - tolerance
            and b[2] > midpoint + tolerance
        )
    ]

    spanning.sort(key=lambda b: (b[1], b[0]))
    remaining = [b for b in blocks if b not in spanning]

    def order_region(region):
        region_left = sorted(
            [b for b in region if is_left(b)],
            key=lambda b: (b[1], b[0]),
        )
        region_right = sorted(
            [b for b in region if is_right(b)],
            key=lambda b: (b[1], b[0]),
        )
        others = sorted(
            [
                b for b in region
                if not is_left(b) and not is_right(b)
            ],
            key=lambda b: (b[1], b[0]),
        )
        return region_left + region_right + others

    ordered = []

    for heading in spanning:
        before = [b for b in remaining if b[1] < heading[1]]
        ordered.extend(order_region(before))

        remaining = [b for b in remaining if b not in before]
        ordered.append(heading)

    ordered.extend(order_region(remaining))

    return ordered, "two_column"


def load_layout_aware_pdf(pdf_path: str | Path) -> list[dict]:
    """
    Extract PDF text using block positions.

    Keep original page numbers and source metadata.
    """
    path = Path(pdf_path)

    if not path.is_file():
        raise FileNotFoundError(f"PDF not found: {path}")

    if path.suffix.lower() != ".pdf":
        raise ValueError("Only PDF files are supported")

    pages = []

    with pymupdf.open(path) as document:
        if document.needs_pass:
            raise ValueError("Password-protected PDF")

        for page_number, page in enumerate(document, start=1):
            blocks = [
                block
                for block in page.get_text("blocks")
                if block[6] == 0 and block[4].strip()
            ]

            if not blocks:
                continue

            ordered, layout = order_page_blocks(
                blocks, page.rect.width
            )

            text = "\n\n".join(
                block[4].strip()
                for block in ordered
            )

            pages.append({
                "text": text,
                "source": path.name,
                "page": page_number,
                "layout": layout,
                "block_count": len(blocks),
            })

    if not pages:
        raise ValueError("No extractable text found in PDF")

    return pages