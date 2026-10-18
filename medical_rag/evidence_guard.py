"""Conservative *context* guard for guideline evidence candidates.

IMPORTANT: This is NOT clinical validation, diagnosis, guideline currency checking,
medical entailment, or verification of an LLM answer. It only enforces a few
explicit high-risk retrieval-context constraints and provenance requirements.
No external dependencies, network requests, or Qdrant writes.

Recommended input: ALL 20 MedCPT-ranked candidates (top_k=20), not just top 3.
That allows the guard to fill gaps with later candidates without inventing text.
"""
from __future__ import annotations

import re
from urllib.parse import urlparse


REQUIRED = ("chunk_id", "source_id", "source", "source_url", "page", "text")


def _word(text: str, token: str) -> bool:
    return bool(re.search(r"(?<!\w)" + re.escape(token) + r"(?!\w)", text, re.I))


def _is_no_known(query: str) -> bool:
    return bool(re.search(
        r"\b(?:no|without)\s+known\s+(?:coronary\s+artery\s+disease|cad)\b",
        query, re.I,
    ))


def _is_known(query: str) -> bool:
    return not _is_no_known(query) and bool(re.search(
        r"\b(?:with\s+)?known\s+(?:coronary\s+artery\s+disease|cad)\b",
        query, re.I,
    ))


def _condition(query: str) -> str | None:
    q = query.lower()
    if "high-risk" in q or "high risk" in q:
        return "high"
    if "intermediate-risk" in q or "intermediate risk" in q:
        return "intermediate"
    if "low-risk" in q or "low risk" in q:
        return "low"
    return None


def _mentions_coronary_cta(query: str) -> bool:
    return bool(re.search(r"\b(?:coronary\s+(?:computed\s+tomography|ct)\s+angiography|ccta)\b",query, re.I))


def _mentions_aortic_cta(query: str) -> bool:
    q = query.lower()
    return bool(re.search(r"\b(?:aortic|aorta|dissection|acute aortic syndrome)\b",q))


def _valid_metadata(item: object) -> str | None:
    if not isinstance(item, dict):
        return "invalid_candidate_type"
    for key in REQUIRED:
        value = item.get(key)
        if not isinstance(value, str) or not value.strip():
            if key == "page":
                continue
            return f"missing_{key}"
    page = item.get("page")
    if not isinstance(page, int) or isinstance(page, bool) or page < 1:
        return "invalid_page"
    parsed = urlparse(item["source_url"])
    if parsed.scheme not in ("https", "http") or not parsed.netloc:
        return "invalid_source_url"
    if len(item["text"].strip()) < 60:
        return "very_short_text"
    return None


def _context_problem(query: str, item: dict) -> str | None:
    sec = str(item.get("section_id") or "")
    title = str(item.get("section_title") or "").lower()
    body = item["text"].lower()
    q = query.lower()

    # Abstract-only evidence is not a specific clinical recommendation.
    if re.match(r"^aim\s*:\s", body) and "methods:" in body:
        return "abstract_not_specific_clinical_evidence"

    # Avoid conflating coronary and aortic angiography unless user compares them.
    coronary = _mentions_coronary_cta(query)
    aortic = _mentions_aortic_cta(query)
    if coronary and not aortic and (sec == "4.2.1" or "acute aortic syndrome" in title):
        return "aortic_cta_not_coronary_cta"
    if aortic and not coronary and sec == "3.1.1":
        return "coronary_cta_not_aortic_cta"

    # Distinct patient populations; section metadata is used conservatively.
    # Page-29 Figure 9 is mislabeled 4.1.2.2 by the PDF chunker, even though
    # its text explicitly concerns *No Known CAD*.
    figure9_no_known = bool(re.search(
        r"figure\s*9\.\s*evaluation\s+algorithm.*?no\s+known\s+cad",
        body[:500], re.I | re.S,
    ))
    if _is_no_known(query):
        if sec.startswith("5.2"):
            return "stable_known_cad_not_no_known_cad"
        if sec == "4.1.2.2" and not figure9_no_known:
            return "acute_known_cad_not_no_known_cad"
        if "known nonobstructive cad" in body[:700] and not figure9_no_known:
            return "known_nonobstructive_cad_mismatch"
    elif _is_known(query):
        if sec == "4.1.2.1":
            return "acute_no_known_cad_not_known_cad"
        if sec.startswith("5.1") and "stable" in q:
            return "stable_no_known_cad_not_known_cad"

    # Explicit acute/stable question should not rely on a section about the
    # opposite presentation. Generic sections are not rejected solely for it.
    explicit_acute = _word(q, "acute") and not _word(q,"stable")
    explicit_stable = _word(q, "stable") and not _word(q,"acute")
    if explicit_acute and sec.startswith("5.") and "stable" in title:
        return "stable_section_for_acute_question"
    if explicit_stable and sec.startswith("4.1") and "acute" in title:
        return "acute_section_for_stable_question"

    risk = _condition(query)
    if explicit_acute and risk == "high" and sec.startswith("4.1.2"):
        return "intermediate_risk_for_high_risk_question"
    if explicit_acute and risk == "low" and (sec.startswith("4.1.2") or sec.startswith("4.1.3")):
        return "higher_risk_for_low_risk_question"
    if explicit_acute and risk == "intermediate" and sec.startswith("4.1.3"):
        return "high_risk_for_intermediate_risk_question"
    return None


def _cta_kind(item: dict) -> str | None:
    sec = str(item.get("section_id") or "")
    title = str(item.get("section_title") or "").lower()
    body = item.get("text", "").lower()
    if sec == "4.2.1" or "acute aortic syndrome" in title:
        return "aortic"
    if sec == "3.1.1" or "coronary computed tomography angiography" in title:
        return "coronary"
    if "coronary ct angiography" in body or re.search(r"\bccta\b", body):
        return "coronary"
    return None


def select_context_consistent_evidence(
    query: str, ranked_evidence: list[dict], top_k: int = 3
) -> dict:
    """Select candidates after basic provenance and explicit context checks.

    This does NOT prove the selected chunks actually answer the question.
    `status='candidate_set'` means only that N candidates passed these checks.
    The caller must still verify groundedness, recency and clinical safety.

    Returns: {evidence, rejected, warnings, status, coverage,
              clinical_validation}. Inputs are not mutated.
    """
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a nonempty string")
    if not isinstance(ranked_evidence, list):
        raise ValueError("ranked_evidence must be a list")
    if not isinstance(top_k, int) or isinstance(top_k, bool) or not 1 <= top_k <= 20:
        raise ValueError("top_k must be an integer in [1, 20]")

    accepted, rejected, warnings = [], [], []
    seen = set()
    for candidate in ranked_evidence:
        reason = _valid_metadata(candidate)
        if reason is None and candidate["chunk_id"] in seen:
            reason = "duplicate_chunk_id"
        if reason is None:
            seen.add(candidate["chunk_id"])
            reason = _context_problem(query, candidate)
        if reason:
            rejected.append({
                "chunk_id": candidate.get("chunk_id") if isinstance(candidate, dict) else None,
                "page": candidate.get("page") if isinstance(candidate, dict) else None,
                "reason": reason,
            })
        else:
            accepted.append(candidate)

    comparative_cta = _mentions_coronary_cta(query) and _mentions_aortic_cta(query)
    selected = accepted[:top_k]
    if comparative_cta and top_k >= 2:
        # Try to cover BOTH imaging purposes; preserve scores/order otherwise.
        represented = {_cta_kind(x) for x in selected}
        missing = {"coronary", "aortic"} - represented
        for kind in sorted(missing):
            substitute = next((x for x in accepted if _cta_kind(x) == kind and x not in selected),None)
            if substitute is not None:
                # Replace lowest ranked chunk with no unique target contribution.
                counts = {k: sum(_cta_kind(x) == k for x in selected) for k in ("coronary","aortic")}
                idx = next((i for i in range(len(selected)-1,-1,-1)
                         if _cta_kind(selected[i]) is None or counts.get(_cta_kind(selected[i]),0)>1),None)
                if idx is not None:
                    selected[idx] = substitute
        selected = sorted(selected,key=lambda x: ranked_evidence.index(x))

    coverage = {}
    if comparative_cta:
        coverage = {kind: any(_cta_kind(x)==kind for x in selected)
                    for kind in ("coronary", "aortic")}
        if not all(coverage.values()):
            warnings.append("incomplete_coronary_vs_aortic_cta_coverage")
    if len(selected) < top_k:
        warnings.append("fewer_than_requested_context_consistent_candidates")
    if not selected:
        warnings.append("no_context_consistent_evidence: do_not_generate_a_clinical_answer")

    # Keep model scores, original hybrid rank and the original reranker rank.
    output = [
        {**e, "rerank_rank": e.get("rank"), "rank": i}
        for i,e in enumerate(selected, start=1)
    ]
    return {
        "evidence": output,
        "rejected": rejected,
        "warnings": warnings,
        "coverage": coverage,
        "status": "insufficient" if not output else (
            "partial" if len(output) < top_k or warnings else "candidate_set"),
        "clinical_validation": "NOT_PERFORMED",
    }
