"""Offline audit: replay saved MedCPT V2.4 rankings through Evidence Guard.

Usage (from project root):
    python -m scripts.audit_medcpt_guard_v24

This audits existing retrieval/reranking results; it DOES NOT perform fresh
retrieval, reranking, LLM generation, network calls, or Qdrant modifications.
The context guard does not constitute clinical validation.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from medical_rag.evidence_guard import select_context_consistent_evidence


DEFAULT_INPUT = Path("reports/reranker_20_full_results.json")
DEFAULT_JSON = Path("reports/medcpt_guard_offline_audit.json")
DEFAULT_MD = Path("reports/medcpt_guard_offline_audit.md")


def _label(item: dict) -> str:
    return (
        f"p.{item.get('page')} / section {item.get('section_id') or 'N/A'}"
        f" / MedCPT rank {item.get('rerank_rank', item.get('rank'))}"
    )


def audit_saved_results(data: dict) -> dict:
    settings = data.get("settings", {})
    if "chunkv24" not in str(settings.get("collection", "")):
        raise ValueError("Expected V2.4 collection in saved benchmark")
    if settings.get("clinical_only") is not True:
        raise ValueError("Expected benchmark with clinical_only=True")
    questions = data.get("questions")
    if not isinstance(questions, list) or not questions:
        raise ValueError("No questions found in saved benchmark")

    rows = []
    for q in questions:
        qid, text = q["id"], q["question"]
        ranked = q.get("rankings", {}).get("MedCPT")
        if not isinstance(ranked, list) or not ranked:
            raise ValueError(f"Q{qid:02}: missing MedCPT ranking")
        if len({x.get("chunk_id") for x in ranked}) != len(ranked):
            raise ValueError(f"Q{qid:02}: duplicate candidate IDs")
        if not all(x.get("reranker_model") == "ncbi/MedCPT-Cross-Encoder" for x in ranked):
            raise ValueError(f"Q{qid:02}: incorrect reranker model metadata")

        before = ranked[:3]
        result = select_context_consistent_evidence(text, ranked, top_k=3)
        selected = result["evidence"]
        selected_ids = {x["chunk_id"] for x in selected}
        prior_ids = {x["chunk_id"] for x in before}
        removed_top3 = [x for x in before if x["chunk_id"] not in selected_ids]
        replacements = [x for x in selected if x["chunk_id"] not in prior_ids]

        rows.append({
            "question_id": qid,
            "topic": q.get("topic", ""),
            "question": text,
            "candidate_count": len(ranked),
            "guard_status": result["status"],
            "clinical_validation": result["clinical_validation"],
            "before_top3": [
                {"chunk_id": x["chunk_id"], "page": x["page"],
                 "section_id": x.get("section_id"), "medcpt_rank": x.get("rank")}
                for x in before
            ],
            "after_top3": [
                {"chunk_id": x["chunk_id"], "page": x["page"],
                 "section_id": x.get("section_id"), "medcpt_rank": x.get("rerank_rank"),
                 "selected_rank": x.get("rank")}
                for x in selected
            ],
            "removed_from_top3": [x["chunk_id"] for x in removed_top3],
            "replacement_chunk_ids": [x["chunk_id"] for x in replacements],
            "rejected_all_candidates": result["rejected"],
            "warnings": result["warnings"],
            "coverage": result["coverage"],
        })

    if len({r["question_id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate question IDs")
    reason_counts = Counter(
        r["reason"] for row in rows for r in row["rejected_all_candidates"]
    )
    return {
        "audit_type": "offline_replay_not_live_inference",
        "source_collection": settings["collection"],
        "clinical_validation": "NOT_PERFORMED",
        "summary": {
            "questions": len(rows),
            "candidate_count_total": sum(row["candidate_count"] for row in rows),
            "status_counts": dict(Counter(row["guard_status"] for row in rows)),
            "questions_with_top3_changes": sum(bool(row["removed_from_top3"] or row["replacement_chunk_ids"]) for row in rows),
            "total_original_top3_removed": sum(len(row["removed_from_top3"]) for row in rows),
            "total_replacements": sum(len(row["replacement_chunk_ids"]) for row in rows),
            "rejection_counts": dict(reason_counts.most_common()),
        },
        "questions": rows,
    }


def render_markdown(audit: dict) -> str:
    s = audit["summary"]
    lines = [
        "# Medical RAG V2.4 — MedCPT + Evidence Guard Offline Audit",
        "",
        "**NOT a clinical validation.** These are simple metadata/context checks",
        "over saved retrieval/reranker output, not fresh model inference or proof of relevance.",
        "",
        f"Collection: `{audit['source_collection']}`",
        f"Questions: {s['questions']} | Candidate pairs: {s['candidate_count_total']}",
        f"Questions with changes in top 3: {s['questions_with_top3_changes']}",
        f"Original top-3 results removed: {s['total_original_top3_removed']} | Replacements: {s['total_replacements']}",
        "",
        "## Per-question results",
        "",
        "| Question | Before MedCPT pages | After Guard pages | Top-3 removed | Status |",
        "|---|---|---|---:|---|",
    ]
    for r in audit["questions"]:
        before = ", ".join(str(x["page"]) for x in r["before_top3"])
        after = ", ".join(str(x["page"]) for x in r["after_top3"])
        lines.append(f"| Q{r['question_id']:02} | {before} | {after} | {len(r['removed_from_top3'])} | {r['guard_status']} |")
    lines += ["", "## Rejection reasons (across all 20 candidates per question)", ""]
    for reason, count in s["rejection_counts"].items():
        lines.append(f"- `{reason}`: {count}")
    lines += [
        "", "## High-priority manual review", "",
        "- Q05: Broad CCTA question; verify acute/stable and known/no-known CAD context.",
        "- Q12: No known CAD; reject known-CAD guidance but check that replacements directly answer.",
        "- Q14: High risk; generic ACS discussion may pass a context filter without answering invasive evaluation.",
        "- Q20: Ensure selected evidence explicitly covers both coronary and aortic CTA.",
        "", "## Limitations", "",
        "- `candidate_set` means context checks passed, NOT clinical correctness or guideline currency.",
        "- This replay cannot measure live reranker latency or a real coordinator integration.",
        "- Quality metrics cannot be inferred without human-reviewed relevance labels for any new top-3 chunks.",
        "- No new model or Qdrant index was loaded or modified.", "",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--json-out", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--md-out", type=Path, default=DEFAULT_MD)
    args = parser.parse_args()
    if not args.input.is_file():
        parser.error(f"Missing {args.input}; run the 20-question reranker benchmark first")
    with args.input.open(encoding="utf-8") as f:
        data = json.load(f)
    audit = audit_saved_results(data)
    for path in (args.json_out, args.md_out):
        path.parent.mkdir(parents=True, exist_ok=True)
    args.json_out.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    args.md_out.write_text(render_markdown(audit), encoding="utf-8")

    s = audit["summary"]
    print("=== MEDCPT + EVIDENCE GUARD: OFFLINE V2.4 AUDIT ===")
    print(f"Questions: {s['questions']} | Saved candidates: {s['candidate_count_total']}")
    print(f"Top-3 changed in {s['questions_with_top3_changes']} questions")
    print(f"Top-3 removed: {s['total_original_top3_removed']} | Replacements: {s['total_replacements']}")
    print("Guard statuses:", s["status_counts"])
    for row in audit["questions"]:
        pages = [x["page"] for x in row["after_top3"]]
        old = [x["page"] for x in row["before_top3"]]
        print(f"Q{row['question_id']:02} | before={old} | after={pages} | removed={len(row['removed_from_top3'])}")
    for qid in (5, 12, 14, 20):
        row = next((r for r in audit["questions"] if r["question_id"] == qid), None)
        if row:
            print(f"\nQ{qid:02} CHECK: {row['question']}")
            for item in row["after_top3"]:
                print(f"  p.{item['page']} | section={item['section_id']} | original MedCPT rank={item['medcpt_rank']}")
            if row["coverage"]:
                print("  comparative CTA coverage:", row["coverage"])
    print("\nWARNING: Guard status does NOT mean clinically validated.")
    print("PASS: Offline audit completed; Qdrant and models were not accessed.")
    print("Reports:", args.md_out, "and", args.json_out)


if __name__ == "__main__":
    main()
