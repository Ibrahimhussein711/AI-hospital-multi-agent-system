"""Regression tests: a TOC must remain a single protected region across pages."""
from copy import deepcopy
from medical_rag.chunker_v2 import chunk_pages_v2


def test_toc_across_pages_does_not_generate_fake_clinical_sections():
    pages = [
        {
            "source": "aha-guideline.pdf", "page": 2,
            "text": (
                "Gulati et al\n\n"
                "CONTENTS Abstract����e368 Top 10 Take-Home Messages����e369\n"
                "4.1.1. Low-Risk Patients With Acute Chest Pain\n"
                "����e392\n"
                "4.1.1.1. Cost-Value Considerations in the Evaluation of\n"
                "Low-Risk Patient����e393\n"
                "4.1.2. Intermediate-Risk Patients With Acute Chest Pain����e393\n"
                "5.1.1. Pretest Risk Probability to Guide Need for Stress and\n"
                "Anatomic Testing����e406\n"
            ),
        },
        {
            "source": "aha-guideline.pdf", "page": 3,
            "text": (
                "Gulati et al\n"
                "5.2.1. Patients With Obstructive CAD Presenting With Stable Chest Pain����e412\n"
                "5.2.1.1. Patients With Prior Coronary Artery Bypass Surgery With\n"
                "Stable Chest Pain����e414\n"
                "Appendix 2 Reviewer Relationships With Industry and\n"
                "Other Entities (Comprehensive)����e448\n\n"
                "TOP 10 TAKE-HOME MESSAGES FOR THE EVALUATION AND DIAGNOSIS OF CHEST PAIN\n"
                "1. Chest Pain Means More Than Pain in the Chest. "
                "Pain, pressure and discomfort can all represent chest pain.\n"
                "5. Testing Not Needed Routinely for Low-Risk Patients. "
                "Routine urgent testing is not indicated in low-risk chest pain.\n"
            ),
        },
        {
            "source": "aha-guideline.pdf", "page": 4,
            "text": "PREAMBLE\nPatients with chest pain benefit from early evaluation.",
        },
    ]
    original = deepcopy(pages)
    chunks = chunk_pages_v2(pages)
    assert pages == original

    toc = [c for c in chunks if c["document_region"] == "table_of_contents"]
    assert toc
    assert {c["page"] for c in toc} == {2, 3}
    assert all(c["section_id"] is None for c in toc)

    # TOC titles must NEVER leak into clinical evidence with false IDs.
    clinical_page_2 = [
        c for c in chunks
        if c["page"] == 2 and c["document_region"] == "main_text"
    ]
    assert all(c["section_id"] is None for c in clinical_page_2)
    assert not any(
        "4.1.1" in c["text"] or "5.1.1" in c["text"]
        for c in clinical_page_2
    )
    assert not any(
        "5.2.1.1" in c["text"]
        for c in chunks
        if c["page"] == 3 and c["document_region"] == "main_text"
    )
    assert any(
        "Chest Pain Means More" in c["text"] and c["document_region"] == "main_text"
        for c in chunks
    )
    assert any(
        "PREAMBLE" in c["text"] and c["document_region"] == "main_text"
        for c in chunks
    )


def test_toc_state_resets_between_documents():
    pages = [
        {"source": "first.pdf", "page": 1,
         "text": "CONTENTS\n4.1.1. Treatment����e392"},
        {"source": "second.pdf", "page": 1,
         "text": "4.1.1. Treatment\nThe treatment of chest pain depends on risk."},
    ]
    chunks = chunk_pages_v2(pages)
    assert any(
        c["source"] == "first.pdf" and c["document_region"] == "table_of_contents"
        for c in chunks
    )
    assert any(
        c["source"] == "second.pdf"
        and c["document_region"] == "main_text"
        and c["section_id"] == "4.1.1"
        for c in chunks
    )


def test_toc_ending_mid_page_does_not_swallow_clinical_summary():
    page = {
        "source": "guide.pdf", "page": 3,
        "text": (
            "CONTENTS\n4.1.1. Low-Risk Patients����e392\n"
            "TOP 10 TAKE-HOME MESSAGES FOR THE EVALUATION AND DIAGNOSIS OF CHEST PAIN\n"
            "Patients with acute chest pain need timely clinical assessment."
        ),
    }
    chunks = chunk_pages_v2([page])
    assert any(c["document_region"] == "table_of_contents" for c in chunks)
    assert any(
        c["document_region"] == "main_text" and "timely clinical assessment" in c["text"]
        for c in chunks
    )
