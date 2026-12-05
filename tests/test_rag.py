from __future__ import annotations

from pathlib import Path

from app.rag.chunking import chunk_text
from app.rag.embeddings import DemoHashingEmbedder
from app.rag.ingestion import ingest_path
from app.rag.retriever import MedicalRetriever


def test_chunking_basic():
    text = "Sentence one. " * 200
    chunks = chunk_text(text, chunk_size=200, overlap=40)
    assert len(chunks) > 1
    assert all(len(c.text) <= 200 + 40 for c in chunks)


def test_chunking_empty_text_returns_nothing():
    assert chunk_text("   ", chunk_size=200, overlap=40) == []


def test_demo_embedder_is_deterministic_and_normalized():
    embedder = DemoHashingEmbedder(dim=64)
    v1 = embedder.embed_one("chest pain and shortness of breath")
    v2 = embedder.embed_one("chest pain and shortness of breath")
    assert v1 == v2
    norm = sum(x * x for x in v1) ** 0.5
    assert abs(norm - 1.0) < 1e-6 or norm == 0.0


def test_ingestion_and_retrieval_end_to_end(tmp_path, settings):
    doc = tmp_path / "guideline.md"
    doc.write_text(
        "# Chest Pain\n\nAcute chest pain with radiation to the arm and diaphoresis "
        "warrants urgent cardiac evaluation.\n\n# Anemia\n\nLow hemoglobin should be "
        "correlated with MCV and reticulocyte count.",
        encoding="utf-8",
    )

    n_chunks = ingest_path(doc, settings)
    assert n_chunks > 0

    retriever = MedicalRetriever(settings)
    results = retriever.retrieve("chest pain cardiac evaluation")
    assert isinstance(results, list)
    assert retriever.knowledge_base_size() >= n_chunks


def test_medical_rag_result_preserves_document_metadata():
    from app.agents.medical_rag.schemas import MedicalRagResult

    result = MedicalRagResult.model_validate({
        "query": "chest pain",
        "synthesis": "Evidence summary.",
        "documents": [{
            "text": "Troponin should be interpreted in clinical context.",
            "source": "acs_guideline.md",
            "score": 0.91,
            "metadata": {
                "doc_id": "ACS_2025",
                "issuing_organization": "ACC/AHA",
                "guideline_version": "2025",
            },
        }],
    })
    document = result.documents[0]
    assert document.metadata["doc_id"] == "ACS_2025"
    assert document.metadata["issuing_organization"] == "ACC/AHA"
    assert document.metadata["guideline_version"] == "2025"


def test_empty_query_returns_no_results(settings):
    retriever = MedicalRetriever(settings)
    assert retriever.retrieve("") == []


def test_reingesting_same_document_is_idempotent(tmp_path, settings):
    doc = tmp_path / "guideline.md"
    doc.write_text("Some clinical reference text about fevers and infections.", encoding="utf-8")

    ingest_path(doc, settings)
    size_after_first = MedicalRetriever(settings).knowledge_base_size()
    ingest_path(doc, settings)  # duplicate ingestion of the identical file
    size_after_second = MedicalRetriever(settings).knowledge_base_size()

    assert size_after_first == size_after_second


def test_ingestion_after_retriever_is_visible_to_retriever(tmp_path, settings):
    """Regression: the API opens the retriever at startup and THEN ingests the
    knowledge base. Both must share one embedded Qdrant client; previously the
    second open hit the folder lock, silently fell back to an in-memory store,
    and the retriever saw 0 chunks."""
    retriever = MedicalRetriever(settings)
    assert retriever.knowledge_base_size() == 0

    doc = tmp_path / "acs.md"
    doc.write_text(
        "# Chest Pain\n\nAcute chest pain radiating to the left arm with diaphoresis "
        "warrants an ECG within 10 minutes and serial troponin.",
        encoding="utf-8",
    )
    n_chunks, total = ingest_path(doc, settings, return_total=True)
    assert n_chunks > 0

    assert retriever.knowledge_base_size() == total >= n_chunks
    assert retriever.retrieve("chest pain ECG troponin")


def test_ingestion_maps_source_register_provenance(settings):
    from pathlib import Path
    kb_dir = Path(__file__).resolve().parent.parent / "data" / "knowledge_base"
    acs_file = kb_dir / "01_Guidelines" / "ACS" / "acs_acc_aha_2025_guideline.md"
    n = ingest_path(acs_file, settings)
    assert n > 0
    hits = MedicalRetriever(settings).retrieve(
        "acute coronary syndrome troponin ECG",
        condition="ACS",
        allowed_agent="clinical_reasoning_agent",
        governance_status="approved",
    )
    assert hits, "Expected ACS guideline chunks filtered by condition and allowed_agent"
    meta = hits[0]["metadata"]
    assert meta["doc_id"] == "ACS_ACC_AHA_2025"
    assert "ACC/AHA" in meta["issuing_organization"]
    assert meta["guideline_version"] == "2025.1"
