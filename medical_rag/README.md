# Medical RAG — Integration & Handoff Guide

> **Read this before integrating the Medical RAG Agent into the hospital Coordinator.**
>
> **Development baseline:** Chunker **v2.4** (`chunking_version="v2_section_aware"`, `chunking_revision="v2.4_toc_boundaries"`). **Not v4.**
>
> **Status (2026-10-17):** core guideline ingestion, hybrid indexing, source-grounded retrieval and the 20-question retrieval benchmark have been implemented and tested locally. The actual Coordinator adapter, integration tests against Ibrahim's current branch, and production-ready deployment remain **pending**. Reranking (Jina / MedCPT) is **experimental, not integrated**.
>
> **Must-read companion:** [`INTEGRATION_CHANGELOG.md`](INTEGRATION_CHANGELOG.md). Review that file and the latest pull-request notes **before every integration or deployment**.

## 1. Quick handoff — what Ibrahim needs to know first

1. **Use the V2.4 collection explicitly**: `HYBRID_V24_COLLECTION_NAME` from `medical_rag.hybrid_store`. `search_hybrid_medical_evidence()` defaults to the **legacy V1 collection**, not V2.4.
2. **Set `clinical_only=True`** for the current clinical-evidence use case. Its default is `False` (all document types). Filtering uses heuristic content classifications; it does not validate clinical correctness.
3. **Do not use `chunker.py` for the chosen pipeline.** Production-bound chunk preparation currently calls `prepare_medical_chunks(..., chunking_version="v2", chunk_size=220, overlap=30)` in `medical_rag/ingestion.py`, which selects `medical_rag/chunker_v2.py` implementing revision **v2.4**.
4. **The local Qdrant database and embeddings are not delivered by Git.** Each machine needs the verified guideline PDF/source manifest and its **own indexing step** (or separately provisioned vector database).
5. **RAG retrieval is not the Coordinator Agent interface.** A small adapter must map `RAGInput(query: str)` to retrieval, and the resulting evidence dictionaries to `RAGOutput(cited_snippets: list[CitedSnippet])` without editing shared schemas unilaterally.
6. **The current evidence corpus is only the 2021 AHA/ACC chest-pain guideline.** Outside that topic, retrieval results should not be treated as relevant guidance without an explicit coverage check.
7. **Do not include unreleased experiments** (`medical_rag/reranker.py`, `scripts/compare_medcpt.py`, `scripts/compare_rerankers.py`) in the production integration just because they exist locally.
8. **Contract changes require an explicit notification to Ibrahim and the affected teammates.** Follow §12 and [`INTEGRATION_CHANGELOG.md`](INTEGRATION_CHANGELOG.md); Git commits alone are not sufficient notification.

## 2. Scope, ownership, and readiness

| Capability | Current state | Integration implication |
|---|---|---|
| Verified PDF/source ingestion | Implemented | Manifest/PDF availability and SHA-256 verification are mandatory. |
| Layout-aware PDF loading + preprocessing | Implemented | May preserve imperfect extracted text, headers and table layout artifacts. |
| V1 fixed-size chunking | Legacy comparison | Do not select accidentally. |
| V2 section-aware chunking | Legacy comparison | Includes observed TOC contamination; do not select. |
| **V2.4 section-aware, TOC- and bibliography-aware chunking** | **Chosen development baseline** | Preserve version and revision metadata. |
| Content classification | Heuristic | Filter bibliography and TOC; still manually validate clinical relevance. |
| Dense embeddings | `BAAI/bge-small-en-v1.5` | Dense vector model/dimension must match collection configuration. |
| Sparse embeddings | `Qdrant/bm25` | Uses named BM25 sparse vectors with IDF modifier. |
| Hybrid retrieval | Dense + BM25 + Qdrant RRF | Fusion score **is not** patient or medical confidence. |
| Citation metadata | Source ID/title/URL, PDF page, section when available | Must propagate into Coordinator-facing cited snippets. |
| Reranking | Experimental | No production-ready model has been chosen; do not assume it is active. |
| Clinical answer generation/medical decision | **Not implemented by retrieval module** | Clinical Reasoning/physician remains responsible; do not present retrieved excerpts as diagnoses. |
| Coordinator wiring | **Not completed or verified on merged team code** | Adapter, configuration and end-to-end tests still required. |

**Owner boundaries:** Medical RAG maintains `medical_rag/`, its dedicated `scripts/`, and RAG-focused tests/docs. Ibrahim coordinates the graph, shared state, AgentBundle and frozen Pydantic contracts. Changes to `schemas/`, `state/`, `graph/`, `services/` must be proposed/reviewed with Ibrahim. The Coordinator contract details below are based on an **earlier separately shared Ibrahim orchestration ZIP snapshot**, *not a verified live snapshot of the current GitHub branch*. Re-check those files immediately before integration.

## 3. File map

| Repository path | Purpose / interaction |
|---|---|
| `medical_rag/chunker.py` | Legacy V1 fixed-length chunker. |
| **`medical_rag/chunker_v2.py`** | **Active V2.4 behavior**; section-aware splitting, `table_of_contents`, `bibliography`, `appendix` boundaries; writes `chunking_revision`. |
| `medical_rag/layout_loader.py` | PDF block extraction in reading order, one-based PDF page metadata. |
| `medical_rag/preprocessor.py` | Whitespace/header cleaning. |
| `medical_rag/source_registry.py` / `source_verifier.py` | Trusted source declarations, SHA checking. |
| `medical_rag/ingestion.py` | `prepare_medical_chunks(...)` adds stable IDs, citations, content classification and metadata. |
| `medical_rag/content_classifier.py` | `classify_medical_chunks()` with explicit region priority; heuristic clinical vs. nonclinical labels. |
| `medical_rag/embedder.py` / `sparse_embedder.py` | Dense BGE embeddings / sparse BM25 vectors and query counterparts. |
| `medical_rag/vector_store.py` | `get_qdrant_client()` obtains the configured Qdrant client. Inspect its storage settings on target machine. |
| `medical_rag/hybrid_store.py` | Collection names, vector schema, metadata validation and `ensure_hybrid_collection()`. |
| `medical_rag/hybrid_indexer.py` | `index_hybrid_chunks()` validates chunk schema and collection/revision compatibility. |
| `medical_rag/hybrid_retriever.py` | `search_hybrid_medical_evidence(...)`; **default collection is V1**, filter default is **False**. |
| `scripts/index_hybrid_v2.py` | Historical V2 indexing/benchmark use. |
| **`scripts/index_hybrid_v24.py`** | **V2.4 indexing script**, currently assumes V1, V2 **and** V2.4 collections already exist. It expects 430 chunks of the currently verified PDF. |
| `scripts/benchmark_medical_20.py` | Read-only 20-question / 3-version benchmark; creates reports. |
| `reports/retrieval_benchmark_summary.md` | Preliminary engineering benchmark summary (if present on the branch). |
| **`medical_rag/INTEGRATION_CHANGELOG.md`** | Integration-sensitive changes, notices and notification rules. |

## 4. Concrete version / index configuration

| Version | Collection | Indexed points on the developer's validated machine | Intended use |
|---|---|---:|---|
| V1 | `medical_guidelines_hybrid_bge_small_en_v15_bm25` | 361 | Historical comparison only |
| V2 | `medical_guidelines_hybrid_bge_small_en_v15_bm25_chunkv2` | 471 | Historical comparison only |
| **V2.4** | **`medical_guidelines_hybrid_bge_small_en_v15_bm25_chunkv24`** | **430** | **Current development baseline** |

These are **observed local counts for the single verified 2021 PDF**, **not** repository-shipped data, nor universal invariants for all medical corpora. All three collections are independent. **Never upsert V2.4 chunks into V2 or V1; never erase old data as an undocumented quick fix.**

V2.4 collection metadata:

```json
{
  "dense_model": "BAAI/bge-small-en-v1.5",
  "sparse_model": "Qdrant/bm25",
  "schema_version": "1",
  "chunking_version": "v2_section_aware",
  "chunking_revision": "v2.4_toc_boundaries"
}
```

Chunks also include `chunking_version` and `chunking_revision`. The `chunk_id` is a deterministic content/source/page-based identifier; indexing maps it to a deterministic Qdrant UUID. Point IDs may match across *different* collections for unchanged chunks, which is fine because the collections are isolated. `document_region` currently includes `main_text`, `table_of_contents`, `bibliography`, and `appendix`.

**Clinical retrieval rule:** `clinical_only=True` accepts only content types `clinical_recommendation`, `clinical_table`, `clinical_discussion`. The filter is applied to both dense and sparse prefetch searches. **Not all accepted chunks are automatically safe, complete or medically relevant**, and not all appendix material is automatically excluded merely because it is in an appendix.

## 5. Prerequisites for a teammate's machine

- Check out/pull the team's branch containing Medical RAG. Work from the **repository root** with Python 3.12 or a Python version supported by installed dependencies.
- Create and activate a virtual environment.
- Install the repository's pinned/maintained requirements **when available**; for the current standalone RAG modules the developer used `qdrant-client`, `fastembed`, `pymupdf`, `pydantic`, `pytest`. These are the observed dependencies, **not an audited lockfile**. `torch`, `transformers`, `safetensors` are needed only by the separate experimental MedCPT path. Confirm CPU/GPU versions before pinning.
- Ensure `data/medical_guidelines/manifest.json` exists, plus the referenced guideline PDF at `data/medical_guidelines/aha_acc_chest_pain_2021.pdf`. Do not assume PDFs or their license rights are included by Git; obtain documents from an authorized source and ensure the recorded **SHA-256** matches the manifest.
- Have adequate local disk/memory for dense and BM25 model downloads and Qdrant. First run may fetch model weights; plan for offline deployment separately.
- Confirm Qdrant local persistence path/config via `get_qdrant_client()` in `medical_rag/vector_store.py`. The developer's local directory was `.rag_qdrant/`; **do not commit it**. Avoid concurrent access to a single local Qdrant storage path from separate processes.
- Never send patient identifiers, raw PHI, Qdrant data or private model tokens to GitHub, reports, log files, or model services without approved security handling.

Suggested environment bootstrapping (PowerShell from the repo root):

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt  # only if this file includes the RAG dependencies in the merged branch
# If RAG deps are not yet included, coordinate with the team before changing requirements.txt:
# python -m pip install qdrant-client fastembed pymupdf pydantic pytest
python -m pytest tests/ -q
```

The Medical RAG developer's last full local suite run reported **160 passed**. That is a historical checkpoint, **not a guarantee** after merging other teammates' code.

## 6. Building a fresh V2.4 index — without V1/V2

**Important existing-script limitation:** `python -m scripts.index_hybrid_v24` was written for the developer's comparison setup, verifies **all three** collections exist, and requires the V2.4 collection to be **empty**. On a fresh laptop with no V1/V2, it will stop. This is expected and should not be 'fixed' by deleting arbitrary collections.

For a **fresh, standalone V2.4 setup** after verifying the manifest/PDF and dependencies, this PowerShell bootstrap uses the public module functions directly. It **does not touch V1/V2** and **refuses to mix with existing V2.4 points**:

```powershell
@'
from medical_rag.ingestion import prepare_medical_chunks
from medical_rag.vector_store import get_qdrant_client
from medical_rag.hybrid_indexer import index_hybrid_chunks
from medical_rag.hybrid_store import (
    HYBRID_V24_COLLECTION_NAME,
    ensure_hybrid_collection,
)

chunks = prepare_medical_chunks(
    "data/medical_guidelines/manifest.json",
    "data/medical_guidelines",
    chunk_size=220,
    overlap=30,
    chunking_version="v2",
)
if not chunks:
    raise RuntimeError("No verified chunks were produced")
if len({c["chunk_id"] for c in chunks}) != len(chunks):
    raise RuntimeError("Duplicate chunk identifiers")
if any(
    c.get("chunking_version") != "v2_section_aware"
    or c.get("chunking_revision") != "v2.4_toc_boundaries"
    for c in chunks
):
    raise RuntimeError("Not V2.4 input")
if any(
    c.get("document_region") in {"table_of_contents", "bibliography"}
    and c.get("content_type") != c["document_region"]
    for c in chunks
):
    raise RuntimeError("Nonclinical region classification mismatch")

client = get_qdrant_client()
try:
    ensure_hybrid_collection(client, HYBRID_V24_COLLECTION_NAME)
    before = client.count(collection_name=HYBRID_V24_COLLECTION_NAME, exact=True).count
    if before != 0:
        raise RuntimeError(f"Existing V2.4 index has {before} points: inspect before rerunning")
    indexed = index_hybrid_chunks(
        client, chunks, collection_name=HYBRID_V24_COLLECTION_NAME, batch_size=32
    )
    after = client.count(collection_name=HYBRID_V24_COLLECTION_NAME, exact=True).count
    assert indexed == len(chunks) == after, (indexed, len(chunks), after)
    print("Indexed:", after)
finally:
    client.close()
'@ | python -
```

For the exact AHA/ACC PDF used in the local test, the expected count is **430**. If the count differs, verify the PDF checksum and ingestion revision; do not blindly adjust the expected value. If indexing fails **after** some batches were upserted, the collection may be partially populated. **Stop, inspect and coordinate recovery**; do not rerun a script that assumes an empty index or delete a collection without team approval.

The V1/V2 comparison workflow is separate: when all three collections exist and V2.4 is empty, `python -m scripts.index_hybrid_v24` is an available experiment-specific indexing command.

## 7. Direct Medical RAG retrieval API (verified from Medical RAG implementation shared in this project)

```python
from medical_rag.vector_store import get_qdrant_client
from medical_rag.hybrid_store import HYBRID_V24_COLLECTION_NAME
from medical_rag.hybrid_retriever import search_hybrid_medical_evidence

client = get_qdrant_client()
try:
    evidence = search_hybrid_medical_evidence(
        query="When is coronary CT angiography appropriate?",
        client=client,
        top_k=5,
        candidate_limit=40,
        collection_name=HYBRID_V24_COLLECTION_NAME,  # REQUIRED: default = V1
        clinical_only=True,                          # REQUIRED for chosen use case
    )
    for hit in evidence:
        print(hit["rank"], hit["source_id"], hit["page"], hit.get("section_id"))
finally:
    client.close()
```

**Input:** non-empty English medical `query` string and a Qdrant `client`; `top_k` 1–50; `candidate_limit` integer `>= top_k` (40 used in benchmarks); `collection_name` is the version-selecting string; `clinical_only` boolean.

**Output:** `list[dict]` ordered by `rank`; each entry includes `text`, `chunk_id`, `source_id`, `source`, `source_url`, `page` (physical **1-based PDF page**, **not** the journal's printed `eNNN` page), source metadata, `content_type`, `point_id`, `fusion_score`, `retrieval_method="hybrid_rrf"`; section and region metadata exist for V2/V2.4 and may be `None` for front matter. The JSON/dict schema is **not** the Coordinator's Pydantic `RAGOutput` schema. Do not treat `fusion_score` as calibrated probability or confidence. No natural-language medical answer is generated here.

## 8. Coordinator contract: what must be adapted, not overwritten

The **separately shared Ibrahim Coordinator ZIP snapshot** defined:

```python
# schemas/agent_io.py (snapshot; verify against currently merged code)
class RAGInput(BaseModel):
    query: str

class CitedSnippet(BaseModel):
    text: str
    source: str

class RAGOutput(StrictOutputModel):
    cited_snippets: list[CitedSnippet] = Field(default_factory=list)
```

Its synchronous `Agent` protocol is `run(data: RAGInput) -> RAGOutput`; output validation uses `extra="forbid"`. **Do not return retrieval `dict` objects directly to the Coordinator**, and do not add `page`, `url`, `score`, `section_id` keys to `RAGOutput` without Ibrahim's explicit schema review. Citation detail can be placed in the existing `CitedSnippet.source` string as an interim bridge.

### Proposed thin adapter (illustration; not yet committed, integrated or end-to-end tested)

After Ibrahim's graph and contract files are actually available on the target branch, an implementation can go in the agreed `agents/rag_agent.py` location:

```python
# Proposed agents/rag_agent.py: coordinate with Ibrahim before merging.
from agents.base import AgentError
from schemas.agent_io import RAGInput, RAGOutput, CitedSnippet
from medical_rag.hybrid_retriever import search_hybrid_medical_evidence
from medical_rag.hybrid_store import HYBRID_V24_COLLECTION_NAME

class RealMedicalRAGAgent:
    def __init__(self, client):
        self.client = client  # managed by workflow/application lifecycle

    def run(self, data: RAGInput) -> RAGOutput:
        try:
            evidence = search_hybrid_medical_evidence(
                query=data.query,
                client=self.client,
                top_k=5,
                candidate_limit=40,
                collection_name=HYBRID_V24_COLLECTION_NAME,
                clinical_only=True,
            )
        except Exception as exc:
            # Do not log patient text or sensitive details in error strings.
            raise AgentError("Medical RAG retrieval unavailable") from exc

        snippets = []
        for item in evidence:
            section = item.get("section_id")
            title = item.get("source_title") or item["source_id"]
            location = f"{title}, PDF p.{item['page']}"
            if section:
                location += f", section {section}"
            location += f", {item['source_url']}"
            snippets.append(CitedSnippet(text=item["text"], source=location))
        return RAGOutput(cited_snippets=snippets)
```

**Adapter considerations:** this example intentionally keeps `source` readable and traceable, does not leak `fusion_score` into a medical confidence field and returns no extra Pydantic keys. It does **not** implement out-of-scope detection, factual entailment, conflict resolution, risk assessment or citation click-through. `AgentError` should surface a failure in the Coordinator trace; do not silently substitute fabricated references. Long snippets may require a reviewed length policy.

### Coordinator call path (from the separate ZIP snapshot)

```text
Patient symptoms + leading Clinical Reasoning differential
       ↓
Coordinator constructs RAGInput(query=...)
       ↓  only if ClinicalReasoningOutput.requires_rag_support is True
RealMedicalRAGAgent.run(data)             ← PROPOSED adapter
       ↓
search_hybrid_medical_evidence(... V2.4, clinical_only=True)
       ↓
RAGOutput(cited_snippets=[CitedSnippet(text=...,source=...)])
       ↓
Coordinator state.rag_result → Final Summary medical_references
```

In that snapshot: `graph/routing.py::route_rag` **skips RAG** unless `reasoning.requires_rag_support` is true; `graph/nodes.py::rag_node` forms the query from `patient.symptoms` plus the **first** `reasoning.differential_possibilities[0].condition`, if present. If the Clinical Reasoning Agent never requests RAG, **no retrieved evidence will be shown**. Ibrahim/Clinical Reasoning teammate must review this gating and query-construction policy together; Medical RAG should not silently change it.

Snapshot integration point: `services/workflow_service.py` has `default_mock_bundle()` and a `rag=MockRAGAgent()` slot, and `run_patient_workflow(patient_data, agents=...)` permits dependency injection. An actual shared instance of `RealMedicalRAGAgent(client)` can replace the `rag` slot **after agreement and tests**. Keep `mocks/` as fallback and avoid modifying graph internals just to swap the adapter.

**Critical:** do not assume these snapshot files/field definitions are already present in `feature/medical-rag-amira` or that the Coordinator ZIP is the latest contract. Confirm after merge. If the shared `RAGOutput` was changed (structured citations, confidence, metadata), stop and align the adapter with the authoritative schema.

## 9. Integration checklist — must pass before switching off MockRAGAgent

- [ ] Ibrahim confirms the **current** `RAGInput`, `CitedSnippet`, `RAGOutput`, `AgentBundle` and `requires_rag_support` definitions.
- [ ] Medical RAG branch and Coordinator branch are merged/reconciled through an approved PR, with no edits to other agents' modules.
- [ ] Dependency versions, Python version and Qdrant local/server deployment mode are agreed; relevant requirements are maintained on the merged branch.
- [ ] Authorized guideline source and manifest pass SHA verification in target environment.
- [ ] Qdrant **V2.4** collection exists with expected metadata; non-empty count and sample payloads have been inspected.
- [ ] Adapter explicitly specifies `HYBRID_V24_COLLECTION_NAME` and `clinical_only=True`.
- [ ] Adapter returns a valid `RAGOutput` (strict Pydantic schema), including source, correct 1-based PDF page and available section for every cited snippet.
- [ ] Negative tests: blank query, missing collection, wrong model metadata, wrong chunking revision, missing/corrupted guideline, no BM25 terms, out-of-scope question, empty results.
- [ ] Coordinator routing test verifies `requires_rag_support=True` calls the **real** adapter and `False` skips RAG.
- [ ] Full graph integration test exercises errors and traceability without hallucinated citations or patient data leakage.
- [ ] Compare retrieval outcomes against retained 20-question benchmark and manually check coronary-vs-aortic CTA context.
- [ ] Ibrahim signs off on any schema/query/routing/agent lifecycle changes; physician/clinical reviewer signs off before clinical use.
- [ ] Git `.gitignore` excludes `.rag_qdrant/`, `.venv/`, model caches, logs with potential PHI, and appropriately handles guidelines/results licensing.

**Do not declare Medical RAG production-ready until this checklist passes.**

## 10. Validation / benchmark evidence

The local 20-question experiment compared three independent collections using:

```text
20 questions × 3 versions × top_k=3 = 180 retrieval results
candidate_limit=40 | clinical_only=True | Dense+BM25/RRF | no reranker
```

Preliminary manual analytical grading (0 irrelevant to 3 directly responsive) favored **V2.4** (observed Precision@3 approximately **80%**, MRR@3 **0.975**, nDCG@3 **0.780** in that preliminary grading). These labels were **not independently clinician-adjudicated**, and the sample is **one guideline only**. Therefore V2.4 is an engineering baseline, **not a validated diagnostic system**. There remain known errors with coronary vs aortic CTA, some section metadata and PDF extraction artifacts. Do not use RRF scores as evidence confidence. Review the benchmark scripts and human-labelled scoring procedure before quoting numbers externally.

Re-run read-only retrieval comparison from repo root (requires all 3 collections indexed):

```powershell
python -m scripts.benchmark_medical_20
```

It produces `reports/medical_20_comparison.md`, `reports/medical_20_full_results.json`, and `reports/medical_20_grading.csv` locally. Fill the grading sheet with *reviewed* `relevance` 0–3 values before running `python -m scripts.benchmark_medical_20 --score`. Don't check in full extracted guideline text, patient data or unreviewed scores as 'clinical validation'. The scripted 20-question benchmark measures **retrieval**, not answer correctness or patient outcomes.

## 11. Known limitations / risks to surface at handoff

| Risk / constraint | Why Ibrahim needs to know | Mitigation or owner |
|---|---|---|
| Default retriever chooses V1 | Coordinator could silently query outdated index | Pass `HYBRID_V24_COLLECTION_NAME` explicitly; add an integration test. |
| Default `clinical_only=False` | TOC, bibliography or administrative material can appear | Pass `True` explicitly; evaluate false negatives from heuristics. |
| `chunker_v2.py` name looks like v2 | Filename alone does not identify actual revision | Check `chunking_revision` and collection metadata, not the filename. |
| `scripts/index_hybrid_v24.py` requires V1/V2 | Fails on a clean deployment even if V2.4 is all that is needed | Use the §6 standalone bootstrap or implement a reviewed dedicated setup CLI. |
| Local Qdrant not pushed | All queries fail until vectors are built/provisioned | Index and verify independently on deployment machine. |
| Citation page numbers differ from journal e-pages | Incorrectly presented citations possible | Label page as **PDF p.N**, include section/DOI. |
| PDF extraction/layout artifacts | Repeated headers, split hyphenation, mixed figures can alter evidence | Examine full text for clinical relevance, validate source. |
| Coronary CTA vs aortic CTA confusion | Wrong clinical context could be surfaced | Clinical reranker / contextual validation + negative regression tests. |
| Only one 2021 guideline | Insufficient coverage for general hospital questions and updates | Corpus scope guard and planned source expansion; verify currency. |
| Reranker not released | Untracked experiment is not production capability | Separate evaluation and versioned integration/notification. |
| Relevance grades are provisional | Numbers can be mistaken for diagnostic validation | Review by subject-matter expert; label assessments preliminary. |
| Coordinator contract from older ZIP | May diverge from authoritative branch | Reconfirm prior to integration; don't patch schemas unilaterally. |
| Potential sensitive query/trace | Patient symptoms may be in Coordinator state/trace | Define PHI redaction, storage, model-hosting and access policies with team. |

## 12. Integration Impact & Change Notices — mandatory team workflow

**Before merging any change to Medical RAG, ask:** “Will Ibrahim, the Coordinator, Clinical Reasoning, the UI or deployment setup need to change anything?” If yes, treat it as **integration-impacting** and update **both** this README and [`INTEGRATION_CHANGELOG.md`](INTEGRATION_CHANGELOG.md) in the *same PR*. Then send a direct notification to Ibrahim and the relevant teammate. A doc commit alone is not a notification.

| Change area | Downstream action / team to notify |
|---|---|
| Default collection / collection name / metadata schema | Ibrahim + deployment: update configuration and bootstrap, reindex if required. |
| Chunker behavior, IDs, version or chunk size | Ibrahim + deployment: rebuild **new versioned** collection, benchmark and update regression tests. |
| Source manifest, verified PDF, date, SHA, corpus scope | Ibrahim + clinical reviewer: provision source, verify checksum, review coverage and reindex; license check. |
| Dense/sparse models, vector dimension or Qdrant scheme | Ibrahim + deployment: model dependencies change, collection incompatibility and reindex; do not silently overwrite. |
| Clinical filter/classification rules | Ibrahim + Clinical Reasoning: retrieval inclusion/exclusion changes, benchmark and false-negative audit. |
| Retrieval default `top_k`, candidate limit, query preprocessing | Ibrahim + Clinical Reasoning: result shape/latency/quality changes and response-time budget may shift. |
| Evidence output/citation field names, page numbering | Ibrahim + UI/summary: update adapter, schema if approved, citation display and tests. |
| RAGInput/RAGOutput/AgentBundle/run() protocol | **Ibrahim approval required before merge**; notify all affected teammates; coordinate contract versioning. |
| RAG gate (`requires_rag_support`) or query construction | Ibrahim + Clinical Reasoning: routing and tests must be reviewed together. |
| New reranker/model or model-hosting (Jina/MedCPT) | Ibrahim + deployment + clinical reviewer: dependencies, latency, benchmark, privacy, failures, score meaning. |
| Storage path, deployment/runtime, secrets or PHI handling | Ibrahim + infrastructure/security: environment, access and monitoring policies. |
| Relevance benchmark criteria/results | Ibrahim + clinical reviewer: update documented baseline; note evaluation method and limitations. |

**Required change notice format** (copy into the PR body and [`INTEGRATION_CHANGELOG.md`](INTEGRATION_CHANGELOG.md)):

```markdown
### Integration change — YYYY-MM-DD
- Change: <what changed and why>
- Code/contract: <files, function signatures, metadata, schema>
- Previous behavior → new behavior: <explicit difference>
- Breaking? <yes/no/unknown>
- Affected teammates: <Ibrahim / Clinical Reasoning / UI / deployment / ...>
- Migration / reindex: <commands or none>
- Validation: <pytest, benchmark, evidence, limitations>
- Rollback: <previous collection/ref and safe steps>
- Communication: <person informed; link to PR/discussion; date>
- Owner: <name/role>
```

If no interface impact occurred, note **“No Coordinator contract change”** in the PR. If impact is uncertain, label it **“Integration review required”**, do not silently merge a breaking change. **Always** review the changelog during PR review; updating it today does **not** auto-update it after future code edits.

## 13. Proposed merge/handoff steps

1. **Medical RAG owner** commits these two docs on `feature/medical-rag-amira` and pushes; open a PR to the team’s chosen integration branch.
2. **Ibrahim** verifies the current shared `RAGInput/RAGOutput` and `AgentBundle` definitions, then agrees on the adapter format, collection configuration and the `requires_rag_support` behavior.
3. **Medical RAG + Ibrahim** implement and test the small Agent adapter **in the agreed agents folder**; keep `mocks/` untouched.
4. **Ibrahim / infrastructure** provision the verified PDF, models and V2.4 Qdrant index on the deployment environment; confirm it is not silently pointing at V1.
5. Run RAG unit tests, graph integration tests, benchmark regression tests, and privacy/clinical review.
6. **Ibrahim** switches the graph's RAG slot from Mock to Real **only after readiness sign-off**; preserve a reversible fallback.

**One-line status to share with the team:** “Medical RAG hybrid retrieval v2.4 is implemented and benchmarked as the current development baseline. Coordinator integration and deployment are pending. Use the V2.4 collection explicitly with `clinical_only=True`, and consult `medical_rag/README.md` + `medical_rag/INTEGRATION_CHANGELOG.md` for every integration-sensitive change.”
