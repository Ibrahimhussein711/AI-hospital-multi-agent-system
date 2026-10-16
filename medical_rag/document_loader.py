from pathlib import Path
import pymupdf


def load_pdf_pages(pdf_path: str | Path) -> list[dict]:
    path = Path(pdf_path)

    if not path.is_file():
        raise FileNotFoundError(f"PDF not found: {path}")

    if path.suffix.lower() != ".pdf":
        raise ValueError("Only PDF files are supported")

    results = []

    with pymupdf.open(path) as document:
        if document.needs_pass:
            raise ValueError("Password-protected PDF")

        for page_number, page in enumerate(document, start=1):
            text = page.get_text("text").strip()

            if text:
                results.append({
                    "text": text,
                    "source": path.name,
                    "page": page_number
                })

    if not results:
        raise ValueError("No extractable text found in PDF")

    return results