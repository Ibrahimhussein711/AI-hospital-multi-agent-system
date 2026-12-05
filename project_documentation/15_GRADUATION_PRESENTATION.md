# 15 · Graduation Presentation (15 Slides)

---

## Slide 1: Project Title & Team
**Title:** Medora — AI Hospital Multi-Agent Clinical Decision Support System  
**Bullets:**
- Graduation Project Prototype: Multi-Agent Clinical Decision Support (CDS)
- Contributors (from repository history): Ibrahim Hussein, Al-Hossein Mahmoud, Amira Azzam, Sara
- Stack: LangGraph, FastAPI, Qdrant, Groq, Ollama (`medgemma:4b`), React + Tailwind CSS
**Visual:** `screenshots/home_dashboard.png`  
**Speaker Notes:** Introduce Medora as an investigational clinical decision-support prototype built to assist acute-care physicians by combining deterministic clinical calculators, governance-filtered RAG, and specialized AI agents.

---

## Slide 2: Problem Statement
**Title:** Clinical Decision-Support Challenges in Acute Care  
**Bullets:**
- Clinicians must rapidly synthesize symptoms, vitals, labs, imaging, and evolving guidelines.
- Monolithic single-LLM assistants hallucinate clinical scores, invent missing data, and lack source attribution.
- Unreliable cloud connectivity or rate limits can break single-point-of-failure pipelines.
**Visual:** `diagrams/01_system_architecture.md`  
**Speaker Notes:** Explain why a single prompt cannot safely handle medical arithmetic, missing data refusal, and multi-modal inputs simultaneously.

---

## Slide 3: Motivation
**Title:** Why Hybrid Deterministic + Multi-Agent AI?  
**Bullets:**
- Separate **arithmetic/clinical rules** (pure Python) from **natural-language synthesis** (LLMs).
- Enforce safety guardrails: age boundaries, discordance detection, and missing-data flagging.
- Preserve strict human-in-the-loop oversight: decision support, never autonomous diagnosis.
**Visual:** Architecture comparison diagram (`diagrams/01_system_architecture.md`)  
**Speaker Notes:** Highlight that clinical safety requires deterministic verification before LLM synthesis, not after.

---

## Slide 4: Project Objectives
**Title:** Core Engineering & Clinical Objectives  
**Bullets:**
- Orchestrate 6 specialized agents in a parallel/sequential LangGraph pipeline.
- Implement deterministic scoring for ACS, Pulmonary Embolism, and Sepsis pathways.
- Ground clinical reasoning in governance-filtered medical guidelines via Qdrant RAG.
- Support real X-ray/CT image uploads alongside zero-setup offline demo reproducibility.
**Visual:** Feature summary table  
**Speaker Notes:** Walk through the four pillars: orchestration, deterministic verification, RAG provenance, and multimodal imaging.

---

## Slide 5: Proposed Solution
**Title:** Medora Clinical OS v2.0  
**Bullets:**
- Decoupled plain-Python agents (`BaseAgent`) orchestrated by LangGraph (`ClinicalWorkflow`).
- Dual-model Groq routing (`openai/gpt-oss-120b` + `qwen/qwen3.8-27b`) + local Ollama `medgemma:4b` vision.
- Real-time SSE streaming dashboard with interactive clinical presets and SBAR handoff.
**Visual:** `screenshots/home_dashboard.png`  
**Speaker Notes:** Show how the solution balances cloud speed, local vision privacy, and offline demo resilience.

---

## Slide 6: System Architecture
**Title:** Layered System & Docker Deployment Architecture  
**Bullets:**
- Frontend: React + Vite + Tailwind served by Nginx (`:3000`, 300s timeout, 15 MB upload cap).
- Backend: FastAPI (`:8000`) with `X-Request-Id`, `X-API-Key`, and rate-limit middleware.
- Vector Store: Qdrant (`:6333`) with `medical_knowledge` collection (55 indexed points).
**Visual:** `diagrams/05_docker_deployment.md`  
**Speaker Notes:** Explain how Nginx proxies `/api/` to FastAPI, while FastAPI connects to Qdrant, Groq Cloud, and host Ollama.

---

## Slide 7: Multi-Agent Workflow
**Title:** Six-Agent LangGraph Execution Flow  
**Bullets:**
- Parallel Fan-Out: `Triage`, `Laboratory`, and `Radiology` run concurrently on intake.
- Fan-In: `Clinical Reasoning` waits for all three and runs deterministic evaluation first.
- Sequential Downstream: `Medical RAG` retrieves guidelines → `Final Agent` produces Summary + SBAR.
**Visual:** `diagrams/02_langgraph_workflow.md`  
**Speaker Notes:** Emphasize that `operator.add` reducers on `trace` and `errors` allow safe parallel execution in LangGraph.

---

## Slide 8: Roles of the Six Agents
**Title:** Specialized Agent Responsibilities  
**Bullets:**
- **Triage**: Urgency (`emergency`/`urgent`/`non_urgent`), red flags, missing info.
- **Lab**: Deterministic reference-range flags (`troponin`, `ckmb`, `ddimer`, `lactate`) + LLM context.
- **Radiology**: Strict Pillow/MIME validation, `896px` resize, Ollama `medgemma:4b` pixel analysis.
- **Clinical Reasoning**: 11 deterministic scores + cross-modal synthesis.
- **Medical RAG**: Condition & governance-filtered Qdrant retrieval + synthesis.
- **Final**: Executive summary, `EvidenceRef` provenance, and `SBARHandoff`.
**Visual:** `diagrams/04_case_processing_sequence.md`  
**Speaker Notes:** Briefly explain how each agent uses a strict Pydantic schema (`AgentResult`).

---

## Slide 9: Medical RAG & Knowledge Base
**Title:** Governance-Filtered RAG with Provenance  
**Bullets:**
- Curated summaries tracked in `00_Source_Register/source_register.json` (SHA-256, version, organization).
- Heading-aware chunking (`800` chars / `120` overlap) + deterministic UUIDv5 idempotent upserts.
- Enforces `governance_status="approved"` and cites issuing organizations (ACC/AHA, NICE, SSC).
**Visual:** `diagrams/03_rag_pipeline.md`  
**Speaker Notes:** Note that `data/knowledge_base/` contains curated educational summaries rather than full publisher PDFs.

---

## Slide 10: Clinical Scoring & Verification
**Title:** Deterministic Scoring & Safety Guardrails  
**Bullets:**
- **ACS**: HEART Score (refuses total score if ECG or Troponin is missing).
- **PE**: Wells PE, gated PERC Rule, YEARS, Age-Adjusted D-Dimer, provisional vs. definitive 2026 AHA PE Categories.
- **Sepsis**: qSOFA (`!=` sepsis diagnosis), SIRS, NEWS2, Sepsis-3, dual-criteria Septic Shock.
- **Verification**: Age Boundary Checker, Discordance vs. Contradiction Detector, Missing Data Engine.
**Visual:** `screenshots/acs_risk_scores.png`  
**Speaker Notes:** Highlight that clinical scores are never computed by an LLM.

---

## Slide 11: Frontend & Live Demonstration
**Title:** Interactive Clinical Cockpit & SBAR Handoff  
**Bullets:**
- 8 one-click clinical presets (4 standard + 4 `IMG` presets with real X-ray/CT scans).
- Live cardiac telemetry pulse monitor during SSE analysis.
- Tabbed results: Action Plan, Risk Scores, SBAR Handoff, Verification, Triage, Labs, Radiology, RAG.
**Visual:** `screenshots/acs_action_plan.png`, `screenshots/acs_sbar_handoff.png`, `screenshots/pneumonia_radiology.png`  
**Speaker Notes:** Walk the committee through the live UI screenshots from intake to SBAR handoff.

---

## Slide 12: Testing Methodology & Actual Results
**Title:** Independent Verification & Automated Testing  
**Bullets:**
- **94/94 automated `pytest` tests passed** in isolated `DEMO_MODE=true` environment.
- **5 live E2E scenarios verified** through FastAPI + Groq + Qdrant + Ollama `medgemma:4b` (normal, incomplete, PE escalation, HTTP 422 invalid input, real Chest X-ray).
- **Frontend production build (`npm run build`)** and **CLI demo (`python demo.py`)** passed.
**Visual:** Test summary table (`16_FINAL_VERIFICATION_REPORT.md`)  
**Speaker Notes:** Clearly distinguish mocked unit tests from real Groq/Qdrant/Ollama integration runs.

---

## Slide 13: Limitations & Medical Safety
**Title:** Known Limitations & Safety Boundaries  
**Bullets:**
- Academic prototype only — **not clinically validated** or approved for patient care.
- Default `DemoHashingEmbedder` is lexical; semantic embeddings require `sentence-transformers`.
- CPU-based Ollama `medgemma:4b` inference takes ~40–140s per image.
- Groq free-tier OTPM quotas may trigger deterministic fallback under heavy load.
**Visual:** Safety disclaimer banner  
**Speaker Notes:** Be transparent about prototype boundaries and explain why clinical accuracy percentages are not claimed.

---

## Slide 14: Future Work
**Title:** Roadmap Beyond Graduation  
**Bullets:**
- Retrospective clinical validation study against benchmark datasets under physician review.
- Package dense semantic embeddings (`sentence-transformers` / `nomic-embed-text`) by default.
- GPU-accelerated multimodal radiology & `pydicom` pixel normalization.
- Redis distributed rate limiting, PostgreSQL audit persistence, and HL7 FHIR integration.
**Visual:** Roadmap timeline  
**Speaker Notes:** Outline clear, realistic next steps for moving from academic prototype toward clinical research.

---

## Slide 15: Conclusion & Q&A
**Title:** Summary & Questions  
**Bullets:**
- Medora successfully integrates 6 specialized agents, 11 deterministic clinical scores, governance-filtered Qdrant RAG, and multimodal radiology vision in a reproducible Docker stack.
- Ready for graduation demonstration and academic evaluation.
- Thank you — Questions & Answers.
**Visual:** `screenshots/home_dashboard.png`  
**Speaker Notes:** Invite questions from the evaluation committee and offer to demonstrate a live case.
