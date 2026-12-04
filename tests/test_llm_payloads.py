"""Tests for LLM prompt size reduction and visible Groq fallbacks."""

import json

from app.clinical_verification.evaluator import run_clinical_pathway_evaluation
from app.utils.prompt_compaction import compact_documents, compact_eval_result


def _eval():
    return run_clinical_pathway_evaluation({
        "age": 58,
        "symptoms": ["chest pain", "shortness of breath", "fever"],
        "medical_history": ["hypertension"],
        "vital_signs": {"heart_rate": 112, "blood_pressure": "150/95", "temperature": 38.5,
                        "oxygen_saturation": 93, "respiratory_rate": 24},
        "lab_results": [{"test": "troponin", "value": 0.8}],
    })


def test_compact_eval_keeps_results_and_drops_boilerplate():
    full = _eval()
    compact = compact_eval_result(full)
    heart = compact["deterministic_scores"]["heart_score"]
    assert heart["total_score"] == full["deterministic_scores"]["heart_score"]["total_score"]
    assert "guideline_citation" not in heart
    assert len(json.dumps(compact)) < len(json.dumps(full)) * 0.75
    # The full object (used by the UI / SBAR) is not mutated.
    assert "guideline_citation" in full["deterministic_scores"]["heart_score"]


def test_compact_documents_truncates_text_and_keeps_provenance():
    docs = [{
        "text": "x" * 2000,
        "source": "acs.md",
        "score": 0.9,
        "metadata": {"doc_id": "ACS_2025", "document_sha256": "abc" * 20, "source_url": "https://example.org"},
    }]
    [doc] = compact_documents(docs, max_chars=100)
    assert doc["source"] == "acs.md" and doc["doc_id"] == "ACS_2025"
    assert len(doc["text"]) <= 101
    assert "document_sha256" not in doc


def test_groq_agent_client_reports_demo_fallback(monkeypatch, settings):
    from app.models.medgemma import GroqMedGemmaClient

    settings.groq_api_key = "test-key"
    client = GroqMedGemmaClient(settings)

    class RateLimited(Exception):
        status_code = 429

    def boom(**_kwargs):
        raise RateLimited("too many tokens")

    monkeypatch.setattr(client._client.chat.completions, "create", boom)
    client.generate_json('# TASK: triage\n{"symptoms": ["chest pain"]}')
    assert client.name == "demo-fallback (Groq unavailable: rate limit)"
