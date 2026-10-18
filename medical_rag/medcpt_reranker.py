"""MedCPT cross-encoder reranking of retrieved medical guideline evidence.

This module does not query or modify Qdrant and does not validate clinical correctness.
Use it after the V2.4 clinical-only hybrid retriever.
"""

import math
from functools import lru_cache

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer


MEDCPT_MODEL_NAME = "ncbi/MedCPT-Cross-Encoder"
REQUIRED_FIELDS = (
    "chunk_id",
    "text",
    "source_id",
    "source",
    "source_url",
    "page",
)


@lru_cache(maxsize=1)
def get_medcpt_model():
    """Load the tokenizer and CPU model once per Python process."""
    tokenizer = AutoTokenizer.from_pretrained(MEDCPT_MODEL_NAME)
    model = AutoModelForSequenceClassification.from_pretrained(
        MEDCPT_MODEL_NAME
    )
    model.eval()
    return tokenizer, model


def rerank_medical_evidence_medcpt(
    query: str,
    evidence: list[dict],
    top_k: int = 3,
    batch_size: int = 4,
) -> list[dict]:
    """Rerank the given candidate pool, preserving evidence and citation metadata.

    The returned `rank` is the NEW rank. `retrieval_rank` is the original
    hybrid rank. `fusion_score` remains untouched. `rerank_score` is a raw
    MedCPT score: it is NOT a probability or clinical confidence value.

    Raises ValueError for invalid inputs and RuntimeError for unexpected
    model outputs. Calling code should decide how to handle model failures.
    """
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Medical query must be a non-empty string")
    if (
        not isinstance(top_k, int)
        or isinstance(top_k, bool)
        or not 1 <= top_k <= 50
    ):
        raise ValueError("top_k must be an integer between 1 and 50")
    if (
        not isinstance(batch_size, int)
        or isinstance(batch_size, bool)
        or not 1 <= batch_size <= 64
    ):
        raise ValueError("batch_size must be an integer between 1 and 64")
    if not isinstance(evidence, list):
        raise ValueError("Evidence must be a list")
    if not evidence:
        return []

    for index, item in enumerate(evidence, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"Evidence item {index} must be a dictionary")
        missing = [
            key for key in REQUIRED_FIELDS
            if key not in item or item[key] is None
            or (isinstance(item[key], str) and not item[key].strip())
        ]
        if missing:
            raise ValueError(
                f"Evidence item {index} missing metadata: {missing}"
            )
        if not isinstance(item["text"], str):
            raise ValueError(f"Evidence item {index} text must be a string")
        page = item["page"]
        if not isinstance(page, int) or isinstance(page, bool) or page < 1:
            raise ValueError(f"Evidence item {index} has an invalid page")

    tokenizer, model = get_medcpt_model()
    scores: list[float] = []

    with torch.inference_mode():
        for start in range(0, len(evidence), batch_size):
            batch = evidence[start:start + batch_size]
            pairs = [[query.strip(), item["text"]] for item in batch]
            inputs = tokenizer(
                pairs,
                padding=True,
                truncation=True,
                max_length=512,
                return_tensors="pt",
            )
            logits = model(**inputs).logits
            if logits.ndim != 2 or logits.shape != (len(batch), 1):
                raise RuntimeError(
                    "Unexpected MedCPT output shape; expected (batch, 1)"
                )
            scores.extend(float(x) for x in logits[:, 0].cpu().tolist())

    if len(scores) != len(evidence) or not all(
        math.isfinite(score) for score in scores
    ):
        raise RuntimeError("MedCPT produced missing or non-finite scores")

    # Stable sort: input order is retained when scores tie.
    ranked = sorted(
        enumerate(evidence),
        key=lambda pair: scores[pair[0]],
        reverse=True,
    )
    return [
        {
            **item,
            "retrieval_rank": item.get("retrieval_rank", item.get("rank", index + 1)),
            "rank": new_rank,
            "rerank_score": scores[index],
            "reranker_model": MEDCPT_MODEL_NAME,
        }
        for new_rank, (index, item) in enumerate(ranked[:top_k], start=1)
    ]
