# Medical RAG — Integration Change Log & Required Team Notices

> **Purpose:** keep Ibrahim, Clinical Reasoning, the Final Summary/UI and deployment teammates informed about **breaking or integration-sensitive changes** to the Medical RAG subsystem. Read this **alongside [`README.md`](README.md)**.
>
> **Important:** this file is a **manual, version-controlled changelog**, **not** an automatic monitor, Slack notification or approval mechanism. The author of each change must update it **and message the affected team members**.

## Baseline handoff (2026-10-17)

**Status:** Medical RAG core retrieval and V2.4 indexing implemented, 20-question benchmark executed, changes pushed to `feature/medical-rag-amira`. Coordinator adapter / full LangGraph integration **not yet implemented and verified**; clinical expert validation and reranking **pending**.

| Component | State / value | Integration-sensitive warning |
|---|---|---|
| Selected chunking | **v2.4**, file `medical_rag/chunker_v2.py` | File name `v2` does **not** mean old V2 is the chosen model. |
| Version | `v2_section_aware` | Required for V2.4 index compatibility. |
| Revision | `v2.4_toc_boundaries` | Required for V2.4 index compatibility. |
| Active development collection | `medical_guidelines_hybrid_bge_small_en_v15_bm25_chunkv24` | **Retriever defaults to V1**, must pass V2.4 explicitly. |
| Dense model | `BAAI/bge-small-en-v1.5` | Model/schema change requires new index. |
| Sparse model | `Qdrant/bm25` (IDF) | Model/schema change requires new index. |
| Content filtering | Set `clinical_only=True` when using as clinical evidence | Function default is `False`; exclusions are heuristic. |
| Ingestion | `prepare_medical_chunks(..., chunk_size=220, overlap=30, chunking_version="v2")` | Change to parameters changes index contents and possibly IDs. |
| Index counts on local test corpus | V1:361; V2:471; **V2.4:430** | Local, single verified 2021 guideline; not prebuilt in Git. |
| Coordinator input contract (older Ibrahim ZIP snapshot) | `RAGInput(query: str)` | Verify latest authoritative `schemas/agent_io.py` at merge time. |
| Coordinator output contract (older Ibrahim ZIP snapshot) | `RAGOutput(cited_snippets: list[CitedSnippet(text, source)])` | Retrieval dict needs adapter; extra output fields forbidden without approval. |
| RAG routing (older Ibrahim ZIP snapshot) | Called only with `requires_rag_support=True` | Clinical Reasoning teammate + Ibrahim must agree on gating and query. |
| Reranker | **Not yet selected or deployed** | Local experiment files are not integration-ready. |
| Known clinical-context risk | Coronary CTA vs aortic CTA mismatch | Must test and address before clinical use. |

### Historical change notes (describing changes already made)

| Date | Change | What teammates should know |
|---|---|---|
| 2026-10-17 | **V1 → V2** added section-aware chunking and section IDs/titles | New chunk semantics and a separate Qdrant collection; **do not** mix versioned points. |
| 2026-10-17 | **V2 → V2.4** fixed Table of Contents boundary recognition across PDF pages and protected bibliography | Old V2 returned TOC entries as clinical evidence. Switch only by selecting the **V2.4 collection**, not by assuming the retriever default changes. |
| 2026-10-17 | Strict index compatibility introduced for V1/V2/V2.4 | Indexer checks `chunking_version` / `chunking_revision` before writing; mixed versions should raise errors. |
| 2026-10-17 | 20-question benchmark across three local collections | V2.4 chosen for **engineering experiments only**. Results preliminary, one guideline, not physician-adjudicated. |
| 2026-10-17 | Standalone integration/handoff guide prepared | Coordinator API contract from earlier ZIP snapshot needs **fresh verification**; existing V2.4 indexing script expects historical collections. |

## Changes that **must** trigger a notification

1. `search_hybrid_medical_evidence()` signature, its **default** collection/filter, or any retrieval output field changes.
2. Collection names, metadata schema, Qdrant storage path, embedding model or BM25 configuration changes.
3. Chunking algorithm/version/revision/size/overlap, source checksum, corpus/manifest or content classification rules change.
4. `RAGInput`, `RAGOutput`, `CitedSnippet`, `AgentBundle`, the Coordinator's query-building policy or `requires_rag_support` routing changes (**Ibrahim approves these**).
5. Reranker enabled/disabled or switched, clinical source coverage expanded, relevance scoring policy modified, or a previous limitation is resolved/introduced.
6. Security / PHI handling, model hosting, environment variables, external APIs, error handling or latency budget changes.

Notify **Ibrahim (Coordinator/Integration)** for every interface/deployment/routing change. Also notify the **Clinical Reasoning teammate** for query/clinical evidence/gating changes; the **Final Summary/UI teammate** for citation display/output changes; **deployment** for models/index/schema/dependencies; and the **clinical reviewer** for medical scope, evidence/risk changes.

## Required per-change entry (copy for each PR)

```markdown
### YYYY-MM-DD — <descriptive change title>

- **Owner:** <name or role>
- **Status:** Proposed / Implemented / Tested / Released
- **Why:** <what problem or request prompted the change>
- **Files/functions/constants changed:** <exact list>
- **Previous → new behavior:** <explicit before/after, including defaults>
- **Does Ibrahim need to change code/config?** Yes / No / Uncertain
- **Contract-breaking?** Yes / No / Uncertain
- **Who must be informed:** Ibrahim, Clinical Reasoning, Final Summary/UI, deployment, clinical reviewer, ...
- **Migration / reindex / dependencies:** <specific instructions or None>
- **Validation:** <test command & actual passing result, benchmark, any remaining limitations>
- **Rollback / compatibility:** <how to revert without losing previous index>
- **Notifications / review:** <links or names, dates, explicit acknowledgment if required>
```

## Merge gate / checklist

- [ ] README + this changelog updated **in same PR** as an integration-sensitive change.
- [ ] Tests confirm schema/data/index compatibility and relevant benchmark regressions.
- [ ] Explicit V2.4 collection selection is not broken, or selection change approved.
- [ ] No unintended modifications to shared schemas, graph, state or other agents' code.
- [ ] Any reindex/migration is documented with a non-destructive rollback.
- [ ] Ibrahim (and relevant teammates) were **directly informed** and approved breaking changes.
- [ ] PR states which parts are **not** integrated or not clinically validated.
- [ ] No local `.rag_qdrant/` data, PDFs without redistribution approval, PHI, model caches or unreviewed large raw result files committed.

**Guidance for future developers:** add an entry for every relevant change; do not replace or silently rewrite historical entries. If a change is not breaking but could change clinical retrieval, still report it. An unchanged README does not prove the code is unchanged—always review the PR diff.
