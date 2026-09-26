# Agent Integration Guide

This document is for the other five team members. It tells you exactly how
to plug your real Agent into the Coordinator that Ibrahim built, without
needing to understand or touch the LangGraph internals.

## 1. Where your Agent implementation goes

Create your real Agent class in `agents/`, e.g.:

```
agents/triage_agent.py           <- Triage teammate
agents/lab_agent.py               <- Laboratory teammate
agents/radiology_agent.py         <- Radiology teammate
agents/clinical_reasoning_agent.py<- Clinical Reasoning teammate
agents/rag_agent.py               <- Medical RAG teammate
```

Do **not** put your Agent in `mocks/` -- that folder is only for the
placeholder implementations and stays untouched so we can always fall back
to it.

## 2. What input your Agent receives / 3. what output it must return

Every contract lives in `schemas/agent_io.py`. Find your Agent's `*Input`
and `*Output` Pydantic models there. Example, for the Laboratory Agent:

```python
from schemas.agent_io import LabInput, LabOutput

class RealLabAgent:
    def run(self, data: LabInput) -> LabOutput:
        # data.tests is a dict[str, float]
        ...
        return LabOutput(abnormal_values=[...], summary="...")
```

| Agent              | Input model               | Output model              |
|---------------------|---------------------------|----------------------------|
| Triage               | `TriageInput`              | `TriageOutput`              |
| Laboratory            | `LabInput`                 | `LabOutput`                 |
| Radiology             | `RadiologyInput`           | `RadiologyOutput`           |
| Clinical Reasoning    | `ClinicalReasoningInput`   | `ClinicalReasoningOutput`   |
| Medical RAG           | `RAGInput`                 | `RAGOutput`                 |

Read the docstrings in `schemas/agent_io.py` -- they explain every field's
purpose and which fields are optional (and why).

## 4. Which schema/Pydantic model you must follow

The ones in the table above. **Do not change these classes** without
talking to Ibrahim first -- changing a contract can break the Coordinator
and everyone else's Agent at once. If your real Agent genuinely needs a
field the contract doesn't have, open an issue / message the team instead
of editing the schema unilaterally.

Your `run()` method must return either:
- an actual instance of your `*Output` class, or
- a plain `dict` with exactly the same fields (no extras -- extra fields are
  rejected by schema validation, on purpose, so bugs surface immediately).

If your Agent needs to signal a handled failure (e.g. an upstream model
timed out), raise `agents.base.AgentError("why it failed")`. Any other
exception is also caught by the Coordinator, but will show up in the trace
as an "Unexpected error" rather than a clean, expected failure.

## 5. How to replace the Mock Agent

One line, in `services/workflow_service.py`:

```python
from agents.lab_agent import RealLabAgent   # your new import

def default_mock_bundle() -> AgentBundle:
    return AgentBundle(
        triage=MockTriageAgent(),
        lab=RealLabAgent(),        # <- was MockLabAgent()
        radiology=MockRadiologyAgent(),
        clinical_reasoning=MockClinicalReasoningAgent(),
        rag=MockRAGAgent(),
        final_summary=MockFinalSummaryAgent(),
    )
```

That's it. Nothing in `graph/`, `state/`, or `schemas/` needs to change.
(You can also mix-and-match: leave everyone else's Agent as a Mock while you
integrate just yours.)

## 6. What files you should NOT modify

- `graph/builder.py`, `graph/nodes.py`, `graph/routing.py`
- `state/schema.py`
- `schemas/agent_io.py`, `schemas/trace.py`, `schemas/patient.py`
- `mocks/` (any file)
- Anyone else's `agents/*_agent.py` file

If you think one of these needs to change, talk to Ibrahim first -- that's
the whole point of freezing the contracts early.

## 7. How to run integration tests

```bash
# from the project root
pip install -r requirements.txt --break-system-packages
pytest tests/test_graph.py -v
```

Once you've wired in your real Agent (per step 5), write a small test that
builds an `AgentBundle` using your real Agent instead of the mock for your
slot, and run it through `run_patient_workflow(patient, agents=your_bundle)`
the same way `tests/test_graph.py` does for the failure/invalid-output
tests. This proves your Agent works **inside the real graph**, not just in
isolation.

## 8. How to report errors

- If a test fails because of the Coordinator/graph itself: open an issue
  tagged `orchestration` and ping Ibrahim directly.
- If your own Agent fails validation against its `*Output` schema, that is
  almost always a bug in your Agent, not the Coordinator -- check the
  `execution_trace` entry for your Agent; `error` will contain the Pydantic
  validation message telling you exactly which field was wrong.

## 9. How your Agent connects to the Coordinator

```
Patient Input
     |
     v
run_patient_workflow(patient_data)      <- services/workflow_service.py
     |
     v
graph.invoke(initial_state(patient))     <- graph/builder.py (LangGraph)
     |
     v
node calls agents.<your_agent>.run(YourInput(...))   <- graph/nodes.py
     |
     v
validated *Output stored back into shared state + trace entry recorded
```

You never call the Coordinator; the Coordinator calls you, exactly once per
case, with exactly the input contract you were given.
