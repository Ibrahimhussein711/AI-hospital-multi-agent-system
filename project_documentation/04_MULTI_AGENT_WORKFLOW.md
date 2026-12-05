# 04 · Multi-Agent Workflow

## 1. LangGraph StateGraph Topology
`ClinicalWorkflow` (`app/graph/workflow.py`) compiles a 6-node `StateGraph` over `ClinicalState` (`app/schemas/clinical_state.py`):
1. **Parallel Fan-Out from `START`**: `triage`, `lab`, and `radiology` execute concurrently on the initial `patient_data` (and optional `_image_bytes`).
2. **Fan-In to `reasoning`**: LangGraph waits for all three intake nodes before invoking `ClinicalReasoningAgent`.
3. **Sequential Downstream**: `reasoning` → `medical_rag` → `final` → `END`.

See [`diagrams/02_langgraph_workflow.md`](diagrams/02_langgraph_workflow.md) and [`diagrams/04_case_processing_sequence.md`](diagrams/04_case_processing_sequence.md).

## 2. Roles of the Six Agents
| Agent | Module | Responsibility & Output Schema |
| --- | --- | --- |
| **TriageAgent** | `app/agents/triage/agent.py` | Assesses urgency (`emergency`, `urgent`, `non_urgent`), extracts symptoms, red flags, and missing info (`TriageResult`). |
| **LabAgent** | `app/agents/lab/agent.py` | Deterministically classifies labs (`high`, `low`, `normal`, `unknown`) against `reference_range` or `DEFAULT_REFERENCE_RANGES` (including `troponin`, `ckmb`, `ddimer`, `lactate`), then calls LLM only if abnormal findings exist (`LabResult`). |
| **RadiologyAgent** | `app/agents/radiology/agent.py` | Validates & resizes image uploads, runs multimodal MedGemma vision (`medgemma:4b`) when available, or falls back to metadata/placeholder (`RadiologyResult`). |
| **ClinicalReasoningAgent** | `app/agents/clinical_reasoning/agent.py` | Runs `run_clinical_pathway_evaluation()` first, then synthesizes cross-modal findings, discordance, and uncertainties (`ClinicalReasoningResult` + attached deterministic scores). |
| **MedicalRagAgent** | `app/agents/medical_rag/agent.py` | Builds clinical search query, retrieves approved chunks from Qdrant (condition + `clinical_reasoning_agent` filter with broad fallback), and synthesizes evidence (`MedicalRagResult`). |
| **FinalAgent** | `app/agents/final/agent.py` | Produces clinician-facing `FinalSummary`, enriches `EvidenceRef` provenance, and deterministically builds `SBARHandoff`. |

## 3. Error Handling & Resilience
Every agent inherits `BaseAgent.run()` (`app/agents/base.py`), which:
- Catches unexpected exceptions and converts them to `AgentResult.fail(..., ErrorCode.INTERNAL_ERROR)`.
- Retries recoverable errors (`recoverable=True`) up to `agent_max_retries` (default `2`) with linear backoff.
- Records `duration_ms` and `model_used` on every execution.
- `GroqMedGemmaClient` uses `max_retries=0` and `reasoning_effort="low"` + `json_object` mode on `openai/gpt-oss-*`, falling back to `DemoMedGemmaClient` on API failure; `GroqQwenClient` falls back to `DemoQwenClient` on 429/timeout.
