"""Compare three local Medical RAG collections on 20 chest-pain questions.

Usage (from repository root):
    python -m scripts.benchmark_medical_20

After humans grade `reports/medical_20_grading.csv` (0-3 relevance):
    python -m scripts.benchmark_medical_20 --score

This script reads Qdrant; it NEVER creates, updates, or deletes collections.
"""

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from medical_rag.vector_store import get_qdrant_client
from medical_rag.hybrid_store import (
    HYBRID_COLLECTION_NAME,
    HYBRID_V2_COLLECTION_NAME,
    HYBRID_V24_COLLECTION_NAME,
)
from medical_rag.hybrid_retriever import search_hybrid_medical_evidence


TOP_K = 3
CANDIDATE_LIMIT = 40
CLINICAL_ONLY = True
REPORT_DIR = Path("reports")
REPORT_PATH = REPORT_DIR / "medical_20_comparison.md"
FULL_RESULTS_PATH = REPORT_DIR / "medical_20_full_results.json"
GRADING_PATH = REPORT_DIR / "medical_20_grading.csv"
SCORES_PATH = REPORT_DIR / "medical_20_scores.md"

COLLECTIONS = {
    "V1": HYBRID_COLLECTION_NAME,
    "V2": HYBRID_V2_COLLECTION_NAME,
    "V2.4": HYBRID_V24_COLLECTION_NAME,
}

# The first five questions are IDENTICAL to the previous benchmark.
# The other 15 test specific, distinct topics within the 2021 AHA/ACC guideline.
QUESTIONS = [
    (1, "ECG", "What is the role of a 12-lead ECG in the initial evaluation of acute chest pain?"),
    (2, "Troponin", "How should high-sensitivity cardiac troponin be used to evaluate acute chest pain?"),
    (3, "Low risk", "What is the recommended management approach for low-risk patients with acute chest pain?"),
    (4, "Intermediate risk", "How should intermediate-risk patients with acute chest pain be evaluated?"),
    (5, "Coronary CTA", "When is coronary CT angiography appropriate for patients presenting with chest pain?"),
    (6, "ECG", "When should serial ECGs be performed if the initial ECG is nondiagnostic in suspected acute coronary syndrome?"),
    (7, "Troponin", "When can a single high-sensitivity cardiac troponin measurement support early rule-out in acute chest pain?"),
    (8, "Decision pathways", "How do clinical decision pathways categorize patients with acute chest pain and suspected ACS?"),
    (9, "Low risk", "What 30-day risk of death or major adverse cardiovascular events defines low-risk acute chest pain?"),
    (10, "Low risk", "Is urgent cardiac diagnostic testing needed routinely for low-risk acute chest pain?"),
    (11, "Intermediate risk", "What is the role of transthoracic echocardiography in intermediate-risk acute chest pain?"),
    (12, "Intermediate risk", "How are intermediate-risk patients with acute chest pain and no known coronary artery disease evaluated?"),
    (13, "Known CAD", "How should new or worsening symptoms be managed in intermediate-risk acute chest pain with known coronary artery disease?"),
    (14, "High risk", "What is the recommended invasive evaluation for high-risk patients presenting with acute chest pain?"),
    (15, "Stable chest pain", "How does pretest probability guide testing in patients with stable chest pain and no known coronary artery disease?"),
    (16, "Stable low risk", "What diagnostic testing options are appropriate for low-risk stable chest pain without known coronary artery disease?"),
    (17, "Stable intermediate-high risk", "When are coronary CT angiography or stress imaging recommended for intermediate-high risk stable chest pain without known CAD?"),
    (18, "Aortic syndrome", "What imaging is recommended for acute chest pain when acute aortic dissection is suspected?"),
    (19, "Shared decision-making", "How should shared decision-making and patient preferences affect chest pain testing decisions?"),
    (20, "Clinical differences", "How does coronary CT angiography for coronary artery disease differ from CT angiography used for suspected aortic dissection?"),
]

GRADING_COLUMNS = [
    "question_id", "topic", "question", "version", "rank",
    "pdf_page", "section_id", "section_title", "content_type",
    "text_preview", "relevance_0_to_3", "notes",
]


def normalize_text(text: str) -> str:
    return " ".join(str(text).split())


def preview(text: str, limit: int = 850) -> str:
    cleaned = normalize_text(text)
    return cleaned if len(cleaned) <= limit else cleaned[:limit] + "..."


def run_benchmark() -> None:
    if len(QUESTIONS) != 20 or len({q[0] for q in QUESTIONS}) != 20:
        raise RuntimeError("Benchmark must have exactly 20 uniquely numbered questions")

    client = get_qdrant_client()
    results_by_query = []
    grading_rows = []
    lines = [
        "# Medical RAG — 20-Question, 3-Version Comparison", "",
        "**Method:** Dense + BM25 with RRF; no reranking; same query/settings for all versions.",
        f"**Settings:** Top K={TOP_K}, candidate limit={CANDIDATE_LIMIT}, clinical_only={CLINICAL_ONLY}.",
        "**Review:** Snippets are truncated for readability. Full text is in medical_20_full_results.json.",
        "**Warning:** Retrieval scores are NOT medical confidence scores, and automatic counts alone do not prove clinical accuracy.",
        "", "## Relevance grading rubric", "",
        "- **0:** Irrelevant or wrong clinical context (e.g., aortic CTA for a coronary CTA question).",
        "- **1:** Broadly related, but does not answer the question.",
        "- **2:** Helpful partial answer or indirect relevant evidence.",
        "- **3:** Direct, specific, clinically relevant guideline evidence.", "",
    ]
    try:
        print("=== READ-ONLY COLLECTION CHECK ===", flush=True)
        for label, name in COLLECTIONS.items():
            if not client.collection_exists(name):
                raise RuntimeError(f"Missing {label} collection: {name}")
            count = client.count(collection_name=name, exact=True).count
            print(f"{label}: {count} points", flush=True)
            if count == 0:
                raise RuntimeError(f"{label} collection is empty: {name}")

        for qid, topic, question in QUESTIONS:
            print(f"Question {qid:02d}/20 — {topic}", flush=True)
            lines.extend([f"## Q{qid:02d} — {topic}", "", f"**{question}**", ""])
            record = {"id": qid, "topic": topic, "question": question, "versions": {}}

            for version, collection in COLLECTIONS.items():
                hits = search_hybrid_medical_evidence(
                    query=question, client=client, top_k=TOP_K,
                    candidate_limit=CANDIDATE_LIMIT,
                    collection_name=collection, clinical_only=CLINICAL_ONLY,
                )
                record["versions"][version] = hits
                lines.extend([f"### {version} — {len(hits)} results", ""])

                for hit in hits:
                    rank = hit["rank"]
                    section = hit.get("section_id") or "N/A"
                    title = hit.get("section_title") or "N/A"
                    region = hit.get("document_region") or "N/A"
                    ctype = hit.get("content_type") or "N/A"
                    page = hit["page"]
                    text = hit["text"]
                    lines.extend([
                        f"**Rank {rank}** — PDF page {page} | Section {section}: {title}",
                        f"- Region: {region} | Content type: {ctype}",
                        f"- Source: {hit.get('source_id', 'N/A')} | Chunk ID: `{hit['chunk_id']}`",
                        "", "> " + preview(text), "",
                    ])
                    grading_rows.append({
                        "question_id": qid, "topic": topic, "question": question,
                        "version": version, "rank": rank, "pdf_page": page,
                        "section_id": section, "section_title": title,
                        "content_type": ctype, "text_preview": preview(text),
                        "relevance_0_to_3": "", "notes": "",
                    })
                if not hits:
                    lines.append("No results returned.\n")
            results_by_query.append(record)

    finally:
        client.close()

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    FULL_RESULTS_PATH.write_text(
        json.dumps({
            "generated_utc": datetime.now(timezone.utc).isoformat(),
            "settings": {
                "top_k": TOP_K, "candidate_limit": CANDIDATE_LIMIT,
                "clinical_only": CLINICAL_ONLY, "reranker": None,
            },
            "collections": COLLECTIONS,
            "questions": results_by_query,
        }, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    with GRADING_PATH.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=GRADING_COLUMNS)
        writer.writeheader()
        writer.writerows(grading_rows)

    print("\n=== BENCHMARK COMPLETE ===")
    print(f"Questions: {len(QUESTIONS)} | Versions: {len(COLLECTIONS)} | Top K: {TOP_K}")
    print(f"Retrieved evidence rows: {len(grading_rows)} (up to 180)")
    print(f"Readable report: {REPORT_PATH}")
    print(f"Full untruncated results: {FULL_RESULTS_PATH}")
    print(f"Manual grading sheet: {GRADING_PATH}")
    print("Next: review retrieved evidence, enter 0-3 in relevance_0_to_3, then run --score.")


def score_benchmark() -> None:
    if not GRADING_PATH.exists():
        raise FileNotFoundError(f"Missing grading sheet: {GRADING_PATH}. Run benchmark first.")
    with GRADING_PATH.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise RuntimeError("Grading sheet is empty")

    by_version = defaultdict(lambda: defaultdict(list))
    incomplete = Counter()
    for row in rows:
        version = row["version"]
        if version not in COLLECTIONS:
            raise ValueError(f"Unknown version in grading sheet: {version}")
        qid = int(row["question_id"])
        rank = int(row["rank"])
        raw = row["relevance_0_to_3"].strip()
        if raw not in {"0", "1", "2", "3"}:
            incomplete[version] += 1
            continue
        by_version[version][qid].append((rank, int(raw)))

    if incomplete or any(len(by_version[v]) != len(QUESTIONS) for v in COLLECTIONS):
        print("Not enough manual relevance grades to calculate a fair winner.")
        for v in COLLECTIONS:
            print(f"{v}: {sum(len(x) for x in by_version[v].values())} graded, "
                  f"{incomplete[v]} ungraded")
        print("Fill every relevance_0_to_3 cell (0-3), then run --score again.")
        return

    total_expected = len(QUESTIONS) * TOP_K
    if any(sum(map(len, by_version[v].values())) != total_expected for v in COLLECTIONS):
        raise RuntimeError("Expected exactly three graded results per version/question")

    # A constant ideal DCG of three grade-3 results evaluates both quality
    # and rank; it does not reward a version merely for having *some* matches.
    ideal_dcg = sum(7.0 / math.log2(rank + 1) for rank in range(1, TOP_K + 1))
    scores = []
    for version in COLLECTIONS:
        per_question = []
        for qid, _, _ in QUESTIONS:
            judgments = sorted(by_version[version][qid])
            ranks = [r for r, _ in judgments]
            if ranks != list(range(1, TOP_K + 1)):
                raise ValueError(f"Duplicate/missing ranks for {version}, Q{qid}")
            labels = [grade for _, grade in judgments]
            dcg = sum((2 ** grade - 1) / math.log2(rank + 1)
                      for rank, grade in judgments)
            first_relevant = next((r for r, grade in judgments if grade >= 2), None)
            per_question.append({
                "q": qid,
                "ndcg": dcg / ideal_dcg,
                "p3": sum(grade >= 2 for grade in labels) / TOP_K,
                "hit3": float(first_relevant is not None),
                "mrr3": 1 / first_relevant if first_relevant else 0.0,
                "top1": labels[0] / 3,
            })
        scores.append({
            "version": version,
            **{k: sum(item[k] for item in per_question) / len(per_question)
               for k in ("ndcg", "p3", "hit3", "mrr3", "top1")},
        })

    scores.sort(key=lambda s: (s["ndcg"], s["p3"], s["mrr3"]), reverse=True)
    lines = [
        "# 20-Question Manual Relevance Scores", "",
        "Human-rated source relevance; this is not validated clinical safety or answer accuracy.",
        "", "| Version | Quality NDCG@3* | Precision@3 | Hit@3 | MRR@3 | Top-1 relevance |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for s in scores:
        lines.append(
            "| {version} | {ndcg:.3f} | {p3:.3f} | {hit3:.3f} | {mrr3:.3f} | {top1:.3f} |".format(**s)
        )
    lines.extend([
        "", "*Quality NDCG@3 uses a fixed ideal of three grade-3 results per question,",
        "so it measures absolute graded usefulness plus order. Relevance >= 2 counts as relevant.",
        "Grades should be checked against the FULL chunk text and source PDF before drawing conclusions.", "",
    ])
    SCORES_PATH.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print(f"Scores saved: {SCORES_PATH}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--score", action="store_true", help="Score a manually graded CSV")
    args = parser.parse_args()
    if args.score:
        score_benchmark()
    else:
        run_benchmark()


if __name__ == "__main__":
    main()
