# Orchestration & Integration -- Architecture

Owner: Ibrahim. Scope: Coordinator/Supervisor, Shared State, Agent Routing,
Orchestration, Integration, Execution Trace, Result Aggregation. Medical
logic of any individual Agent is explicitly out of scope (see
`docs/AGENT_INTEGRATION.md`).

## 1. What the report requires from this role

From the report (sections 9, 10, 11, 17):

- The Coordinator is built as a **LangGraph `StateGraph`**: each Agent is a
  node, edges are **conditional** based on available data.
- Responsibilities: **Routing**, **Orchestration** (parallel execution of
  Lab/Radiology), **Conflict resolution** (surfaced explicitly, never
  silently resolved), **Report assembly**, **State management** across the
  whole run.
- A **state trace** is kept automatically and must be exposed for the
  (future, out-of-scope) Agent Workflow Visualization screen.
- The system is **not** an autonomous diagnostic tool -- the final summary
  is a decision-support artifact; the physician decides.

## 2. What I implemented now vs. postponed

**Implemented now** (this repository):
- Shared state, typed schemas, Agent contracts (Steps 2-3)
- Modular project structure (Step 4)
- Real LangGraph Coordinator with conditional routing (Steps 5, 8)
- Six Mock Agents conforming to the contracts (Step 6)
- Swappable Agent architecture via dependency injection (Step 7)
- Explicit error handling + execution trace (Steps 9-10)
- Result aggregation into a Physician Case Summary (Step 11)
- Full automated test suite + demo script (Steps 12-13, 18)
- This documentation set + Git workflow (Steps 14-15, 17)
- A clean service boundary ready for FastAPI (Step 16)

**Postponed (Advanced version / other roles' scope, per the report):**
- Real medical logic inside any Agent (Triage/Lab/Radiology/Clinical/RAG)
- The actual Computer Vision model, Qdrant ingestion, RBAC, PostgreSQL,
  Authentication, Dashboard/Frontend, real parallel *execution* (today's
  "parallel" branches are logically independent but LangGraph executes them
  within the same superstep; true concurrency/async can be added later
  without changing the graph shape)
- FastAPI HTTP layer itself (only the call boundary is prepared)

## 3. Project structure

```
ai_hospital_orchestrator/
├── graph/            # LangGraph Coordinator: nodes, routing, builder
├── state/            # Shared state (HospitalState TypedDict)
├── schemas/           # Pydantic contracts: patient input, agent I/O, trace
├── agents/            # Agent Protocol + where REAL agents will live
├── mocks/             # Mock agents (placeholder implementations)
├── services/          # run_patient_workflow() -- future FastAPI boundary
├── config/            # Orchestrator-level settings (error policy, etc.)
├── utils/             # Custom exceptions
├── tests/             # pytest suite
├── docs/              # This documentation
├── demo.py            # `python demo.py`
├── requirements.txt
└── pytest.ini
```

## 4. Shared State

See `state/schema.py` for full field-by-field docstrings. Summary:

```mermaid
classDiagram
    class HospitalState {
        PatientData patient
        TriageOutput triage_result
        LabOutput lab_result
        RadiologyOutput radiology_result
        ClinicalReasoningOutput clinical_reasoning
        RAGOutput rag_result
        FinalSummary final_summary
        list~str~ conflicts
        str workflow_status
        list~WorkflowError~ errors
        list~TraceEntry~ execution_trace
    }
```

`errors` and `execution_trace` use an **append reducer** so that Lab and
Radiology, which run in the same parallel step, don't overwrite each other's
entries.

## 5. Agent Contracts

Defined in `schemas/agent_io.py`. Every Agent's `*Output` model forbids
extra fields (`extra="forbid"`), so a malformed return value is caught by
Pydantic validation rather than silently accepted.

| Agent | Input | Output |
|---|---|---|
| Triage | `TriageInput` | `TriageOutput` |
| Laboratory | `LabInput` | `LabOutput` |
| Radiology | `RadiologyInput` | `RadiologyOutput` |
| Clinical Reasoning | `ClinicalReasoningInput` | `ClinicalReasoningOutput` |
| Medical RAG | `RAGInput` | `RAGOutput` |
| Final Summary (Coordinator-built, see Engineering Decision below) | `FinalSummaryInput` | `FinalSummary` |

> **Engineering Decision:** the report describes the final summary as
> something the Coordinator itself assembles, not an independently-modeled
> Agent. We still expose it behind the same `Agent` protocol
> (`MockFinalSummaryAgent`) purely for architectural consistency and future
> swappability -- this is not explicitly required by the report.

## 6. Graph / Routing

```mermaid
flowchart TD
    START --> Triage
    Triage --> LabGate{Lab data available?}
    Triage --> RadGate{Imaging data available?}
    LabGate -- yes --> Lab
    LabGate -- no --> SkipLab
    RadGate -- yes --> Radiology
    RadGate -- no --> SkipRadiology
    Lab --> Clinical[Clinical Reasoning]
    SkipLab --> Clinical
    Radiology --> Clinical
    SkipRadiology --> Clinical
    Clinical --> RagGate{RAG support requested?}
    RagGate -- yes --> RAG[Medical RAG]
    RagGate -- no --> SkipRAG
    RAG --> Aggregate[Aggregate / Final Summary]
    SkipRAG --> Aggregate
    Aggregate --> END
```

`route_lab`, `route_radiology`, `route_rag` (in `graph/routing.py`) are the
pure functions that make these decisions, based only on `HospitalState`.

## 7. Error Handling

Policy (`config/settings.py`):
- **Triage failing is critical**: nothing downstream can run safely without
  it (Clinical Reasoning explicitly checks for this and records a `SKIPPED`
  trace entry rather than guessing).
- **All other Agent failures are non-critical** by default: the workflow
  records the error and the trace, and continues with that Agent's result
  as `None`.
- Errors are **never** silently dropped: every failure produces both a
  `WorkflowError` (in `state["errors"]`) and a `TraceEntry` with
  `status=FAILED` or `status=INVALID_OUTPUT`.

## 8. Execution Trace

Every node invocation appends one `TraceEntry` (`schemas/trace.py`):
`agent_name`, `status`, `started_at`, `finished_at`, `duration_ms`,
`input_summary`, `output_summary`, `error`. This is exactly the shape needed
to power the (future) Agent Workflow Visualization screen -- the frontend
itself is out of scope for this role.

## 9. Testing

See `docs/TESTING.md` and `tests/test_graph.py`.

## 10. Integration

See `docs/AGENT_INTEGRATION.md`.
