"""Unit tests for Shared RAG, Metadata Filtering, and Evidence Traceability."""

import uuid
import pytest
from app.config import Settings
from app.rag.chunking import chunk_text
from app.rag.retriever import MedicalRetriever
from app.rag.embeddings import build_embedder
from app.rag.qdrant_client import QdrantStore


class TestChunkingWithHeadings:
    def test_chunk_preserves_section_headings(self):
        markdown_text = (
            "# Top Level Title\n\n"
            "Introduction paragraph.\n\n"
            "## Section 1: Initial Clinical Evaluation\n\n"
            "ECG must be acquired within 10 minutes of arrival.\n\n"
            "## Section 2: Biomarkers\n\n"
            "High-sensitivity cardiac troponin is preferred over conventional assays.\n"
        )
        chunks = chunk_text(markdown_text, chunk_size=300, overlap=50, metadata={"source": "test.md"})
        assert len(chunks) >= 2
        sections = [c.metadata.get("section") for c in chunks]
        assert any(s and "Initial Clinical Evaluation" in s for s in sections)
        assert any(s and "Biomarkers" in s for s in sections)


class TestRAGRetrieverAndGovernance:
    def test_retriever_governance_filter(self, tmp_path):
        qdrant_dir = str(tmp_path / "qdrant_test_dir")
        settings = Settings(
            qdrant_url="",
            qdrant_local_path=qdrant_dir,
            qdrant_collection="test_kb",
            embedding_backend="demo",
            rag_top_k=5,
        )

        store = QdrantStore(settings)
        embedder = build_embedder(settings)

        id1 = str(uuid.uuid4())
        id2 = str(uuid.uuid4())

        v1 = embedder.embed_one("ACC/AHA 2025 Approved ACS Guidelines for coronary syndrome")
        v2 = embedder.embed_one("Unverified experimental draft on coronary protocols")

        # Upsert 2 chunks: one approved, one draft
        store.upsert(
            ids=[id1, id2],
            vectors=[v1, v2],
            payloads=[
                {
                    "text": "ACC/AHA 2025 Approved ACS Guidelines for coronary syndrome",
                    "source": "acs.md",
                    "doc_id": "ACS_2025",
                    "governance_status": "approved",
                    "condition": "ACS",
                    "allowed_agents": "triage_agent",
                },
                {
                    "text": "Unverified experimental draft on coronary protocols",
                    "source": "draft.md",
                    "doc_id": "DRAFT_2026",
                    "governance_status": "draft",
                    "condition": "ACS",
                    "allowed_agents": "triage_agent",
                },
            ],
        )

        retriever = MedicalRetriever(settings)

        # Retrieve with default governance_status="approved"
        approved_results = retriever.retrieve("coronary guidelines", top_k=5, governance_status="approved")
        assert len(approved_results) == 1
        assert approved_results[0]["metadata"]["doc_id"] == "ACS_2025"
        assert approved_results[0]["metadata"]["governance_status"] == "approved"

        # Check filtering by condition (no PE documents exist)
        pe_results = retriever.retrieve("coronary guidelines", condition="PE")
        assert len(pe_results) == 0

        # Check filtering by allowed_agent
        agent_results = retriever.retrieve("coronary guidelines", allowed_agent="triage_agent")
        assert len(agent_results) == 1
