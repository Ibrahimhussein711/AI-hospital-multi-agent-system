
# Medical RAG — Hybrid Retrieval Benchmark

## Objective

Compare three medical document chunking strategies to
identify the most suitable baseline for clinical evidence
retrieval.

## Dataset

- Source: 2021 AHA/ACC Chest Pain Guideline
- Evaluation questions: 20
- Retrieval results evaluated: 180
- Retrieval method: Dense + BM25 with RRF
- Top K: 3
- Candidate limit: 40
- Clinical filtering: Enabled
- Reranking: Disabled

## Compared Versions

| Version | Indexed Chunks | Strategy |
|---|---:|---|
| V1 | 361 | Fixed-size chunking |
| V2 | 471 | Section-aware chunking |
| V2.4 | 430 | Section-aware with improved TOC detection |

## Key Findings

1. V2.4 eliminated the observed table-of-contents-only
   contamination in the benchmark's top-three results.

2. V2.4 improved retrieval of direct recommendations
   for low-risk and intermediate-risk chest pain.

3. Section-aware chunking preserved section metadata,
   improving citation traceability compared with V1.

4. Some retrieval errors remain, including confusion
   between coronary CTA and aortic CTA.

5. Some retrieved sections contain incomplete headings
   or document formatting artifacts.

## Development Decision

V2.4 was selected as the provisional development
baseline for the next retrieval experiments.

This is an engineering decision, not clinical validation.

## Evaluation Limitations

- Only one clinical guideline was evaluated.
- The benchmark contains 20 questions.
- Retrieval relevance grading is preliminary.
- Clinical relevance labels require expert review.
- The results do not establish diagnostic accuracy
  or clinical safety.

## Next Steps

1. Compare Jina and MedCPT reranking.
2. Evaluate ranking quality using reviewed relevance labels.
3. Investigate coronary CTA versus aortic CTA confusion.
4. Validate citation accuracy and section metadata.
5. Expand evaluation to additional clinical guidelines.
