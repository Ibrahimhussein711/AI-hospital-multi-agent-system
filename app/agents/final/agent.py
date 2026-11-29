from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import ValidationError

from app.agents.base import BaseAgent
from app.agents.final.prompts import FINAL_SYSTEM_PROMPT, build_final_prompt
from app.agents.final.schemas import EvidenceRef, FinalSummary, SBARHandoff
from app.models.groq_client import QwenClient, QwenUnavailableError
from app.schemas.common import AgentResult, ErrorCode, now
from app.utils.json_extract import extract_json


class FinalAgent(BaseAgent):
    name = "final"

    def __init__(self, qwen_client: QwenClient, max_retries: int = 2, retry_backoff_seconds: float = 0.5):
        self._client = qwen_client
        self.max_retries = max_retries
        self.retry_backoff_seconds = retry_backoff_seconds

    def _run(self, payload: dict[str, Any]) -> AgentResult:
        started = now()
        clinical_reasoning = payload.get("clinical_reasoning")
        if not clinical_reasoning:
            return AgentResult.fail(
                self.name, ErrorCode.EMPTY_INPUT, "clinical_reasoning is required for the final summary.",
                started_at=started,
            )

        rag_context = payload.get("rag_context") or []
        patient_data = payload.get("patient_data") or {}
        user_prompt = build_final_prompt(patient_data, clinical_reasoning, rag_context)

        try:
            raw_text = self._client.generate(FINAL_SYSTEM_PROMPT, user_prompt, max_tokens=1200)
            raw = extract_json(raw_text)
        except QwenUnavailableError as exc:
            return AgentResult.fail(self.name, ErrorCode.MODEL_UNAVAILABLE, str(exc), recoverable=True, started_at=started)
        except ValueError as exc:
            return AgentResult.fail(self.name, ErrorCode.MALFORMED_MODEL_OUTPUT, str(exc), started_at=started)

        try:
            result = FinalSummary.model_validate(raw)
        except ValidationError as exc:
            return AgentResult.fail(
                self.name, ErrorCode.VALIDATION_ERROR,
                f"Final summary failed schema validation: {exc.errors()}",
                started_at=started,
            )

        # Enrich evidence references with provenance metadata from rag_context
        enriched_evidence: list[EvidenceRef] = []
        rag_map = {doc.get("source"): doc for doc in rag_context if isinstance(doc, dict)}
        for ev in result.evidence:
            doc_info = rag_map.get(ev.source) or (rag_context[0] if rag_context else {})
            meta = doc_info.get("metadata", {}) if isinstance(doc_info, dict) else {}
            enriched_evidence.append(EvidenceRef(
                source=ev.source,
                score=ev.score,
                doc_id=meta.get("doc_id") or doc_info.get("doc_id"),
                issuing_organization=meta.get("issuing_organization") or doc_info.get("issuing_organization"),
                guideline_version=meta.get("guideline_version") or doc_info.get("guideline_version"),
                section=meta.get("section") or doc_info.get("section"),
                document_sha256=meta.get("document_sha256") or doc_info.get("document_sha256"),
                source_url=meta.get("source_url") or doc_info.get("source_url"),
                governance_status=meta.get("governance_status") or doc_info.get("governance_status", "approved"),
            ))
        result.evidence = enriched_evidence

        # Attach deterministic clinical scores & safety evaluations
        result.deterministic_scores = clinical_reasoning.get("deterministic_scores")
        result.discordance_analysis = clinical_reasoning.get("discordance_analysis")
        result.missing_pathway_data = clinical_reasoning.get("missing_pathway_data")

        # Generate structured SBAR clinical handoff report
        result.sbar_handoff = self._generate_sbar(patient_data, clinical_reasoning, result, rag_context)

        return AgentResult.ok(self.name, result.model_dump(mode="json"), model_used=self._client.name, started_at=started)

    def _generate_sbar(
        self,
        patient_data: dict[str, Any],
        clinical_reasoning: dict[str, Any],
        final_summary: FinalSummary,
        rag_context: list[dict[str, Any]],
    ) -> SBARHandoff:
        age = patient_data.get("age", "Unknown age")
        sex = patient_data.get("sex", "Unknown sex")
        symptoms = ", ".join(patient_data.get("symptoms", [])) or "Acute emergency presentation"
        vitals = patient_data.get("vital_signs") or {}
        bp = vitals.get("blood_pressure", "Not recorded")
        hr = vitals.get("heart_rate", "N/R")
        rr = vitals.get("respiratory_rate", "N/R")
        spo2 = vitals.get("oxygen_saturation", "N/R")
        temp = vitals.get("temperature", "N/R")

        situation = (
            f"Case {patient_data.get('case_id', 'Unknown')}: {age}yo {sex} presenting with {symptoms}. "
            f"Current Vitals: BP {bp}, HR {hr} bpm, RR {rr}/min, SpO2 {spo2}%, Temp {temp}°C."
        )

        history = ", ".join(patient_data.get("medical_history", [])) or "None reported"
        meds = ", ".join(patient_data.get("medications", [])) or "None reported"
        allergies = ", ".join(patient_data.get("allergies", [])) or "No known drug allergies"
        background = (
            f"Past Medical History: {history}. Medications: {meds}. Allergies: {allergies}."
        )

        # Assessment includes clinical reasoning & deterministic risk scores
        score_lines = []
        scores = clinical_reasoning.get("deterministic_scores") or {}
        if "heart_score" in scores:
            hs = scores["heart_score"]
            total = hs.get("total_score")
            if total is None:
                score_lines.append(f"HEART Score: Incomplete ({hs.get('status', 'incomplete')})")
            else:
                score_lines.append(f"HEART Score: {total}/10 ({hs.get('risk_category', 'unclassified')})")
        if "wells_pe" in scores:
            w = scores["wells_pe"]
            score_lines.append(
                f"Wells PE: {w.get('score', 'Incomplete')} "
                f"({w.get('two_tier_category', 'unclassified')}; "
                f"{w.get('three_tier_category', 'unclassified')} pretest risk)"
            )
        if "perc_rule" in scores:
            p = scores["perc_rule"]
            if p.get("applicable"):
                outcome = (
                    "PE ruled out"
                    if p.get("pe_ruled_out")
                    else f"{p.get('criteria_met_count', 0)}/8 low-risk criteria met"
                )
                score_lines.append(f"PERC Rule: Applicable ({outcome})")
            else:
                score_lines.append("PERC Rule: Not applicable (pretest probability not low)")
        if "aha_2026_pe_category" in scores:
            cat = scores["aha_2026_pe_category"]
            title = cat.get("title") or f"Category {cat.get('category', 'Unknown')}"
            score_lines.append(f"2026 AHA PE Classification: {title}")
        if "qsofa" in scores:
            q = scores["qsofa"]
            score_lines.append(
                f"qSOFA: {q.get('score')}/3 ({q.get('adverse_outcome_risk', 'risk not classified')})"
            )
        if "news2" in scores:
            n = scores["news2"]
            score_lines.append(
                f"NEWS2: {n.get('score')}/20 ({n.get('risk_category', 'unclassified')} risk)"
            )

        scores_summary = "; ".join(score_lines) if score_lines else "Standard clinical monitoring"
        assessment = (
            f"{final_summary.summary} Key Findings: {'; '.join(final_summary.key_findings[:3])}. "
            f"Objective Deterministic Scores: {scores_summary}."
        )

        rec_steps = "; ".join(final_summary.recommended_next_steps_for_clinician_review) or "Physician review and confirmation."
        missing_data = clinical_reasoning.get("missing_pathway_data", {})
        missing_guidance = missing_data.get("clinical_guidance", "")
        recommendation = (
            f"Recommended Next Steps: {rec_steps}. "
            f"{'Priority Missing Data: ' + missing_guidance if missing_guidance else ''}"
        )

        citations = []
        for doc in rag_context:
            meta = doc.get("metadata", {}) if isinstance(doc, dict) else {}
            doc_id = meta.get("doc_id") or doc.get("doc_id") or doc.get("source", "")
            org = meta.get("issuing_organization") or doc.get("issuing_organization", "")
            ver = meta.get("guideline_version") or doc.get("guideline_version", "")
            citation = f"{org} ({doc_id} v{ver})" if doc_id else ""
            if citation and citation not in citations:
                citations.append(citation)

        return SBARHandoff(
            situation=situation,
            background=background,
            assessment=assessment,
            recommendation=recommendation,
            guideline_citations=citations,
            prepared_at=datetime.now(timezone.utc).isoformat(),
        )
