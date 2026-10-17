import copy

import pytest

from medical_rag.chunker_v2 import chunk_pages_v2


def make_page(text, page=1, source="guideline.pdf"):
    return {
        "text": text,
        "source": source,
        "page": page,
        "layout": "two_column",
    }


def test_separates_medical_risk_sections():
    pages = [
        make_page(
            "4.1.1. Low-Risk Patients\n\n"
            "Low-risk patients require appropriate "
            "clinical risk assessment.\n\n"
            "4.1.2. Intermediate-Risk Patients\n\n"
            "Intermediate-risk patients may require "
            "additional diagnostic evaluation."
        )
    ]

    chunks = chunk_pages_v2(
        pages,
        chunk_size=80,
        overlap=10,
    )

    assert len(chunks) == 2

    assert chunks[0]["section_id"] == "4.1.1"
    assert chunks[1]["section_id"] == "4.1.2"

    assert "Low-risk patients" in chunks[0]["text"]
    assert "Intermediate-risk patients" not in chunks[0]["text"]

    assert "Intermediate-risk patients" in chunks[1]["text"]


def test_preserves_medical_citation_metadata():
    pages = [
        make_page(
            "4.1.1. Low-Risk Patients\n\n"
            "Clinical assessment is required.",
            page=22,
            source="aha_acc_2021.pdf",
        )
    ]

    chunks = chunk_pages_v2(pages)

    assert len(chunks) == 1

    chunk = chunks[0]

    assert chunk["source"] == "aha_acc_2021.pdf"
    assert chunk["page"] == 22
    assert chunk["layout"] == "two_column"
    assert chunk["chunk_index"] == 0

    assert chunk["section_id"] == "4.1.1"
    assert chunk["section_title"] == "Low-Risk Patients"

    assert chunk["chunking_version"] == "v2_section_aware"


def test_preserves_section_context_across_pages():
    pages = [
        make_page(
            "4.1.1. Low-Risk Patients\n\n"
            "Clinical risk assessment is important.",
            page=10,
        ),
        make_page(
            "Follow-up clinical evaluation may "
            "be required.",
            page=11,
        ),
    ]

    chunks = chunk_pages_v2(
        pages,
        chunk_size=80,
        overlap=10,
    )

    assert len(chunks) == 2

    assert chunks[0]["section_id"] == "4.1.1"
    assert chunks[1]["section_id"] == "4.1.1"

    assert chunks[0]["page"] == 10
    assert chunks[1]["page"] == 11

    assert "Follow-up" not in chunks[0]["text"]
    assert "Clinical risk assessment" not in chunks[1]["text"]


def test_preserves_medical_negation_and_units():
    clinical_text = (
        "4.2. Clinical Assessment\n\n"
        "The patient does not require immediate "
        "additional testing solely on this result. "
        "Troponin concentration was 10 ng/L. "
        "ECG findings must be interpreted "
        "alongside clinical history."
    )

    chunks = chunk_pages_v2(
        [make_page(clinical_text)],
        chunk_size=100,
        overlap=10,
    )

    assert len(chunks) == 1

    text = chunks[0]["text"]

    assert "does not require" in text
    assert "10 ng/L" in text
    assert "ECG findings" in text


def test_section_context_resets_for_new_source():
    pages = [
        make_page(
            "4.1.1. Low-Risk Patients\n\n"
            "Clinical risk evaluation.",
            source="source_a.pdf",
        ),
        make_page(
            "A different medical guideline "
            "begins here.",
            source="source_b.pdf",
        ),
    ]

    chunks = chunk_pages_v2(pages)

    assert len(chunks) == 2

    assert chunks[0]["section_id"] == "4.1.1"
    assert chunks[1]["section_id"] is None

    assert chunks[1]["source"] == "source_b.pdf"


def test_does_not_modify_original_pages():
    pages = [
        make_page(
            "4.1.1. Low-Risk Patients\n\n"
            "Original clinical text."
        )
    ]

    original = copy.deepcopy(pages)

    chunk_pages_v2(pages)

    assert pages == original


@pytest.mark.parametrize(
    "chunk_size,overlap",
    [
        (0, 0),
        (-1, 0),
        (10, 10),
        (10, -1),
        (True, 0),
        (10, False),
    ],
)
def test_rejects_invalid_chunk_settings(
    chunk_size,
    overlap,
):
    with pytest.raises(ValueError):
        chunk_pages_v2(
            [make_page("Medical text.")],
            chunk_size=chunk_size,
            overlap=overlap,
        )



def test_heading_only_is_not_standalone_evidence():
    pages = [
        make_page(
            "2.3. Diagnostic Testing\n\n"
            "2.3.1. ECG Assessment\n\n"
            "An ECG should be obtained and reviewed "
            "during the initial evaluation of acute "
            "chest pain."
        )
    ]

    chunks = chunk_pages_v2(
        pages,
        chunk_size=80,
        overlap=0,
    )

    # A parent section heading alone is not evidence.
    assert not any(
        chunk["text"].strip()
        == "2.3. Diagnostic Testing"
        for chunk in chunks
    )

    # The clinical content must still be preserved.
    assert any(
        chunk["section_id"] == "2.3.1"
        and "An ECG should be obtained" in chunk["text"]
        for chunk in chunks
    )


def test_short_clinical_statement_is_preserved():
    clinical_statement = (
        "A normal ECG does not exclude ACS. "
        "Clinical findings must be interpreted "
        "alongside cardiac troponin measurements."
    )

    pages = [
        make_page(
            "2.3.1. ECG Assessment\n\n"
            + clinical_statement
        )
    ]

    chunks = chunk_pages_v2(
        pages,
        chunk_size=80,
        overlap=0,
    )

    assert any(
        clinical_statement in chunk["text"]
        for chunk in chunks
    )



def test_bibliography_does_not_create_clinical_sections():
    pages = [
        make_page(
            "4.3. Clinical Assessment\n\n"
            "Patients with acute chest pain require "
            "appropriate clinical evaluation.\n\n"
            "REFERENCES\n\n"
            "1. Smith J, Brown A, et al. "
            "Clinical cardiovascular research. "
            "J Cardiol. 2021;45:100-110.",
            page=54,
        ),
        make_page(
            "2.1. History\n\n"
            "1. Amsterdam EA, Wenger NK, et al. "
            "Guideline for acute coronary syndromes.\n\n"
            "2.1.1. A Focus on Women\n\n"
            "2. Hemal K, et al. "
            "Cardiovascular outcomes in women.",
            page=55,
        ),
    ]

    chunks = chunk_pages_v2(
        pages,
        chunk_size=100,
        overlap=0,
    )

    # Clinical text before REFERENCES must remain available.
    clinical = [
        c for c in chunks
        if "Patients with acute chest pain require" in c["text"]
    ]

    assert clinical
    assert clinical[0].get("document_region") != "bibliography"

    # References on the same page must be identified.
    reference_chunks = [
        c for c in chunks
        if "Smith J" in c["text"]
    ]

    assert reference_chunks
    assert all(
        c.get("document_region") == "bibliography"
        for c in reference_chunks
    )

    # Subsequent reference pages must not create
    # misleading clinical section metadata.
    page_55 = [
        c for c in chunks
        if c["page"] == 55
    ]

    assert page_55

    assert all(
        c.get("document_region") == "bibliography"
        for c in page_55
    )

    assert all(
        c.get("section_id") is None
        for c in page_55
    )

    # Original reference text must not disappear.
    assert any(
        "Amsterdam EA" in c["text"]
        for c in page_55
    )


def test_references_heading_with_hidden_unicode_character():
    pages = [
        make_page(
            "4.3. Clinical Assessment\n\n"
            "Patients with acute chest pain require "
            "appropriate clinical evaluation.\n\n"
            "\u200dREFERENCES\n"
            "PREAMBLE\n"
            "1. Institute of Medicine. "
            "Clinical Practice Guidelines.",
            page=54,
        ),
        make_page(
            "2.1. History\n\n"
            "15. Levine GN, Bates ER, et al. "
            "Guideline for cardiovascular intervention.",
            page=55,
        ),
    ]

    chunks = chunk_pages_v2(
        pages,
        chunk_size=100,
        overlap=0,
    )

    clinical = [
        chunk for chunk in chunks
        if chunk["document_region"] == "main_text"
    ]

    references = [
        chunk for chunk in chunks
        if chunk["document_region"] == "bibliography"
    ]

    assert clinical
    assert references

    assert any(
        "Patients with acute chest pain require" in chunk["text"]
        for chunk in clinical
    )

    assert any(
        "Institute of Medicine" in chunk["text"]
        for chunk in references
    )

    assert all(
        chunk["document_region"] == "bibliography"
        and chunk["section_id"] is None
        for chunk in chunks
        if chunk["page"] == 55
    )

    assert any(
        "Levine GN" in chunk["text"]
        for chunk in references
    )