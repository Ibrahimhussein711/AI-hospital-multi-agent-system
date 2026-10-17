from copy import deepcopy

from medical_rag.chunker_v2 import chunk_pages_v2


def test_contents_headings_do_not_get_clinical_section_ids():
    pages = [
        {"source": "guide.pdf", "page": 2, "text": "CONTENTS\n4.1.1. Low-Risk Patients With Acute Chest Pain\b����e392\n4.1.2. Intermediate-Risk Patients With Acute Chest Pain����e395"},
        {"source": "guide.pdf", "page": 3, "text": "5.3.5. Stress CMR Cost-Value Considerations\b����e419\nTop 10 Take-Home Messages\n5. Testing Not Needed Routinely for Low-Risk Patients. For low-risk patients, urgent diagnostic testing is not needed."},
        {"source": "guide.pdf", "page": 25, "text": "4.1.1. Low-Risk Patients With Acute Chest Pain\nRecommendations for Low-Risk Patients With Acute Chest Pain\n1. Patients with acute chest pain need clinical risk assessment."},
    ]
    original = deepcopy(pages)
    chunks = chunk_pages_v2(pages)
    assert pages == original
    toc = [c for c in chunks if c["document_region"] == "table_of_contents"]
    assert toc
    assert all(c["section_id"] is None for c in toc)
    assert all(c["page"] in (2, 3) for c in toc)
    takeaways = [c for c in chunks if "Testing Not Needed Routinely" in c["text"]]
    assert takeaways and takeaways[0]["document_region"] == "main_text"
    assert takeaways[0]["section_id"] is None
    guidance = [c for c in chunks if c["page"] == 25]
    assert guidance and guidance[0]["section_id"] == "4.1.1"
    assert guidance[0]["document_region"] == "main_text"


def test_bibliography_still_protected():
    pages = [
        {"source": "guide.pdf", "page": 54, "text": "Clinical conclusion.\n\n\u200dREFERENCES\n1. Research citation. Circulation. 2021;144:e393-e421."},
        {"source": "guide.pdf", "page": 55, "text": "2. More citation."},
        {"source": "guide.pdf", "page": 78, "text": "References end.\n\nAppendix 1. Author Relationships With Industry."},
    ]
    chunks = chunk_pages_v2(pages)
    assert "main_text" in {c["document_region"] for c in chunks}
    assert "bibliography" in {c["document_region"] for c in chunks}
    assert "appendix" in {c["document_region"] for c in chunks}
    assert all(c["section_id"] is None for c in chunks if c["document_region"] != "main_text")


def test_wrapped_contents_heading_is_not_a_real_section():
    pages = [{
        "source": "guide.pdf", "page": 2,
        "text": "4.1.1. Low-Risk Patients With\nAcute Chest Pain\b��������e392\n",
    }]
    chunks = chunk_pages_v2(pages)
    assert chunks
    assert all(c["document_region"] == "table_of_contents" for c in chunks)
    assert all(c["section_id"] is None for c in chunks)
