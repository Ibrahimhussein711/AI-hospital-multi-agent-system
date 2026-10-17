import pytest

from medical_rag.content_classifier import (
    classify_content,
    classify_medical_chunks,
)


@pytest.mark.parametrize(
    "text, expected",
    [
        (
            "2021 Chest Pain Guideline CONTENTS "
            "Abstract e368 Top 10 Take-Home Messages",
            "table_of_contents",
        ),
        (
            "1. Patel M, Smith J. Prehospital ECG. "
            "J Am Coll Cardiol. 2012;60:806-811. "
            "2. Smith A, Brown B. Cardiac markers. "
            "Clin Chem. 2010;56:941-943.",
            "bibliography",
        ),
        (
            "Table 6. Sample Clinical Decision Pathways "
            "Used to Define Risk in Acute Chest Pain.",
            "clinical_table",
        ),
        (
            "COR LOE Recommendations 1. In patients "
            "presenting with acute chest pain, "
            "clinical evaluation is recommended.",
            "clinical_recommendation",
        ),
        (
            "Patients with acute chest pain require "
            "assessment of symptoms, ECG findings, "
            "and cardiac biomarkers.",
            "clinical_discussion",
        ),
    ],
)
def test_classify_medical_content(text, expected):
    assert classify_content(text) == expected


@pytest.mark.parametrize(
    "text",
    ["", "   ", None],
)
def test_reject_invalid_content(text):
    with pytest.raises(ValueError, match="non-empty"):
        classify_content(text)


def test_preserve_medical_metadata():
    original = {
        "chunk_id": "medical-chunk-001",
        "text": (
            "COR LOE Recommendations 1. "
            "Initial chest pain assessment is recommended."
        ),
        "source_id": "aha-acc-chest-pain-2021",
        "source": "aha_acc_chest_pain_2021.pdf",
        "page": 8,
        "source_url": (
            "https://doi.org/10.1161/CIR.0000000000001029"
        ),
    }

    results = classify_medical_chunks([original])

    assert len(results) == 1

    result = results[0]

    assert result["content_type"] == (
        "clinical_recommendation"
    )
    assert result["classification_method"] == "heuristic_v1"

    for key, value in original.items():
        assert result[key] == value

    # Classification must not modify the input.
    assert "content_type" not in original


def test_empty_chunks():
    assert classify_medical_chunks([]) == []


def test_preserve_clinical_text_containing_contents():
    text = (
        "The contents of the discharge summary should "
        "include ECG findings and troponin results."
    )

    assert classify_content(text) == (
        "clinical_discussion"
    )

def test_detect_administrative_appendix():
    chunks = [
        {
            "text": (
                "Appendix 2. Reviewer Relationships "
                "With Industry and Other Entities."
            ),
            "source_id": "aha-2021",
            "page": 81,
        },
        {
            "text": (
                "Financial Benefit, Speakers Bureau, "
                "Ownership and Principal Employment."
            ),
            "source_id": "aha-2021",
            "page": 81,
        },
    ]

    results = classify_medical_chunks(chunks)

    assert len(results) == 2

    for result in results:
        assert result["content_type"] == "administrative"
        assert result["classification_method"] == "page_context_v2"


def test_preserve_clinical_recommendation_on_mixed_page():
    chunks = [
        {
            "text": (
                "Appendix 2. Reviewer Relationships "
                "With Industry and Other Entities."
            ),
            "source_id": "medical-001",
            "page": 10,
        },
        {
            "text": (
                "COR LOE Recommendations 1. "
                "Patients with acute chest pain "
                "require clinical evaluation."
            ),
            "source_id": "medical-001",
            "page": 10,
        },
    ]

    results = classify_medical_chunks(chunks)

    assert results[0]["content_type"] == "administrative"

    assert (
        results[1]["content_type"]
        == "clinical_recommendation"
    )


def test_preserve_clinical_appendix():
    chunks = [
        {
            "text": (
                "Appendix 3. Clinical pathways for "
                "ECG and troponin assessment in "
                "patients with acute chest pain."
            ),
            "source_id": "medical-001",
            "page": 40,
        }
    ]

    results = classify_medical_chunks(chunks)

    assert (
        results[0]["content_type"]
        == "clinical_discussion"
    )


def test_bibliography_page_context():
    citation = (
        "1. Patel M, Smith J. Prehospital ECG. "
        "J Am Coll Cardiol. 2012;60:806-811. "
        "2. Brown A, Lee K. Cardiac markers. "
        "Clin Chem. 2010;56:941-943."
    )

    chunks = [
        {
            "text": citation,
            "source_id": "medical-001",
            "page": 58,
        }
        for _ in range(3)
    ]

    chunks.append({
        "text": (
            "Continuation of a previously listed "
            "research study citation."
        ),
        "source_id": "medical-001",
        "page": 58,
    })

    results = classify_medical_chunks(chunks)

    assert all(
        result["content_type"] == "bibliography"
        for result in results
    )

    assert (
        results[3]["classification_method"]
        == "page_context_v2"
    )


def test_page_context_isolated_by_source():
    chunks = [
        {
            "text": (
                "Appendix 2. Reviewer Relationships "
                "With Industry and Other Entities."
            ),
            "source_id": "source-a",
            "page": 20,
        },
        {
            "text": (
                "Chest pain evaluation includes "
                "clinical history, ECG, and biomarkers."
            ),
            "source_id": "source-b",
            "page": 20,
        },
    ]

    results = classify_medical_chunks(chunks)

    assert results[0]["content_type"] == "administrative"

    assert (
        results[1]["content_type"]
        == "clinical_discussion"
    )


def test_table_of_contents_continuation_chunks():
    """Detect TOC chunks split across the same PDF page."""

    chunks = [
        {
            "text": (
                "2021 Chest Pain Guideline CONTENTS "
                "Abstract e368 Introduction e372"
            ),
            "source_id": "aha-acc-chest-pain-2021",
            "page": 2,
        },
        {
            "text": (
                "4. Choosing the Right Pathway e387 "
                "4.1. Acute Chest Pain e389 "
                "4.1.1. Low-Risk Patients e392"
            ),
            "source_id": "aha-acc-chest-pain-2021",
            "page": 2,
        },
        {
            "text": (
                "4.3.3. Other Considerations e405 "
                "5. Stable Chest Pain e406 "
                "5.1. Pretest Risk Probability e407"
            ),
            "source_id": "aha-acc-chest-pain-2021",
            "page": 2,
        },
    ]

    results = classify_medical_chunks(chunks)

    assert len(results) == 3

    assert all(
        result["content_type"] == "table_of_contents"
        for result in results
    )

    assert results[0]["classification_method"] == "heuristic_v1"

    assert all(
        result["classification_method"] == "page_context_v2"
        for result in results[1:]
    )

    # The original source text must remain unchanged.
    for original, result in zip(chunks, results):
        assert result["text"] == original["text"]


def test_preserve_bibliography_document_region():
    """Bibliography regions must not become clinical evidence."""

    chunks = [
        {
            "text": (
                "Patients with acute chest pain require "
                "appropriate clinical evaluation."
            ),
            "source_id": "aha-acc-2021",
            "page": 54,
            "document_region": "main_text",
        },
        {
            "text": (
                "2.1. History 1. Amsterdam EA, Wenger NK, "
                "et al. Guideline for cardiovascular care. "
                "Circulation. 2014;130:e344-e426."
            ),
            "source_id": "aha-acc-2021",
            "page": 54,
            "document_region": "bibliography",
        },
    ]

    results = classify_medical_chunks(chunks)

    assert len(results) == 2

    # Clinical text must remain clinical.
    assert results[0]["content_type"] == (
        "clinical_discussion"
    )

    # Explicit bibliography regions must take priority.
    assert results[1]["content_type"] == "bibliography"

    # Metadata must be preserved.
    assert results[1]["document_region"] == "bibliography"
    assert results[1]["page"] == 54

    # Original input must remain unchanged.
    assert "content_type" not in chunks[0]
    assert "content_type" not in chunks[1]



def test_preserve_table_of_contents_document_region():
    from medical_rag.content_classifier import classify_medical_chunks

    chunks = [
        {
            "source_id": "aha-acc-2021",
            "page": 2,
            "text": "4.1.1. Low-Risk Patients With Acute Chest Pain e392",
            "document_region": "table_of_contents",
        },
        {
            "source_id": "aha-acc-2021",
            "page": 2,
            "text": "Patients with acute chest pain require clinical evaluation.",
            "document_region": "main_text",
        },
    ]

    results = classify_medical_chunks(chunks)

    assert results[0]["content_type"] == "table_of_contents"
    assert results[0]["classification_method"] == "document_region_v2"

    assert results[1]["content_type"] == "clinical_discussion"

    # The original input must remain unchanged.
    assert all("content_type" not in chunk for chunk in chunks)