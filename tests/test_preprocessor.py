from medical_rag.preprocessor import preprocess_pages
import pytest



def make_pages():
    values = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]

    return [
        {
            "source": "cardiology.pdf",
            "page": index,
            "text": (
                "Circulation Clinical Guideline\n"
                f"Troponin {value} ng/L\n"
                f"Clinical observation for case {index}"
            ),
        }
        for index, value in enumerate(values, start=1)
    ]


def test_remove_repeated_header():
    cleaned = preprocess_pages(make_pages())

    assert len(cleaned) == 10

    for page in cleaned:
        assert "Circulation Clinical Guideline" not in page["text"]
        assert page["source"] == "cardiology.pdf"


def test_preserve_different_lab_values():
    original = make_pages()
    cleaned = preprocess_pages(original)

    for original_page, cleaned_page in zip(
        original, cleaned, strict=True
    ):
        expected_value = original_page["text"].splitlines()[1]

        assert expected_value in cleaned_page["text"]









@pytest.mark.parametrize(
    "clinical_statement",
    [
        "No evidence of myocardial infarction",
        "Troponin 10 ng/L measured at baseline",
        "Recommendation: Obtain a 12-lead ECG",
        "Medication dose recorded as 300 mg",
    ],
)
def test_preserve_repeated_clinical_content(
    clinical_statement,
):
    pages = [
        {
            "source": "medical_guideline.pdf",
            "page": number,
            "text": (
                "Circulation Clinical Guideline\n"
                f"{clinical_statement}\n"
                f"Unique section for page {number}"
            ),
        }
        for number in range(1, 11)
    ]

    cleaned = preprocess_pages(pages)

    assert len(cleaned) == 10

    for original, result in zip(
        pages, cleaned, strict=True
    ):
        # Repeated boilerplate should be removed.
        assert (
            "Circulation Clinical Guideline"
            not in result["text"]
        )

        # Clinical information must never be removed
        # solely because it appears repeatedly.
        assert clinical_statement in result["text"]

        # Preserve citation metadata.
        assert result["page"] == original["page"]
        assert result["source"] == original["source"]