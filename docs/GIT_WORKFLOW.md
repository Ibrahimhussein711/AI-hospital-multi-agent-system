# Git / Team Workflow (6 developers)

Practical, not enterprise-grade -- sized for a graduation project.

## File ownership

| Path | Owner |
|---|---|
| `graph/`, `state/`, `schemas/`, `services/`, `config/`, `utils/`, `tests/`, `docs/`, `demo.py` | Ibrahim (Orchestration & Integration) |
| `agents/triage_agent.py` | Triage teammate |
| `agents/lab_agent.py` | Laboratory teammate |
| `agents/radiology_agent.py` | Radiology teammate |
| `agents/clinical_reasoning_agent.py` | Clinical Reasoning teammate |
| `agents/rag_agent.py` | Medical RAG teammate |
| `mocks/` | Shared -- read-only reference, don't edit without discussion |
| Dashboard/Frontend repo (separate) | Frontend teammate(s) |

`agents/base.py` (the `Agent` Protocol) is **shared, frozen** once agreed --
treat it like `schemas/agent_io.py`: changes need team sign-off.

## Branch naming

```
feature/<owner>-<short-description>
# e.g.
feature/ibrahim-langgraph-coordinator
feature/sara-lab-agent
feature/omar-rag-agent
fix/<owner>-<short-description>
```

## Commit convention (Conventional Commits, lightweight)

```
feat(lab-agent): implement reference-range lookup
fix(coordinator): handle triage failure without crashing clinical node
docs(integration): clarify RAGInput.query construction
test(graph): add invalid-output case for radiology
```

## Avoiding merge conflicts

- Each teammate works **only** inside their own `agents/<name>_agent.py`
  file plus their own test file (`tests/test_<name>_agent.py`).
- Nobody edits `schemas/agent_io.py`, `state/schema.py`, `graph/*.py`, or
  `mocks/*.py` without opening a PR that the whole team reviews -- these are
  the shared contracts everyone depends on.
- Because each Agent lives in its own file, two teammates working in
  parallel essentially never touch the same lines.

## Integrating a completed Agent

1. Teammate opens a PR with `agents/<name>_agent.py` + their own tests.
2. Ibrahim reviews that it satisfies the `Agent` protocol and the
   `*Input`/`*Output` contract (usually: does `RealXAgent().run(...)` type-check
   and pass the existing contract-shape tests).
3. Merge the PR.
4. Ibrahim (or the teammate, once comfortable) flips one line in
   `services/workflow_service.py::default_mock_bundle` from the Mock to the
   Real implementation.
5. Run `pytest` -- if it still passes, integration is done for that Agent.

## What teammates should NOT modify

- `graph/builder.py`, `graph/nodes.py`, `graph/routing.py`
- `state/schema.py`
- `schemas/agent_io.py`, `schemas/trace.py`, `schemas/patient.py`
- `mocks/` (any file) -- these stay as the fallback reference
- Someone else's `agents/*_agent.py`
