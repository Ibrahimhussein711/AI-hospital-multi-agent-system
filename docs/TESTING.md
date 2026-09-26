# Manual Testing Guide

You don't need to understand the code to follow this checklist. Run these
from the project root (`ai_hospital_orchestrator/`).

## Setup (once)

```bash
pip install -r requirements.txt --break-system-packages
```

## Scenario 1 -- Full case (symptoms + lab + x-ray)

```bash
python demo.py
```

Expected:

```
Triage               ✓
Laboratory           ✓
Radiology            ✓
Clinical Reasoning   ✓
Medical RAG          ✓
Final Summary        ✓
...
WORKFLOW COMPLETED
```

## Scenario 2 -- No X-ray (Radiology must be skipped)

```bash
pytest tests/test_graph.py::test_no_xray_skips_radiology -v
```

Expected: `PASSED`. This test asserts `radiology_result is None` and that
the trace shows Radiology as `SKIPPED`, never `SUCCESS`.

If you want to see it printed instead of just pass/fail, open a Python
shell:

```bash
python3 -c "
from schemas.patient import PatientData, LabData
from services.workflow_service import run_patient_workflow

patient = PatientData(patient_id='manual-2', symptoms='chest pain', lab_data=LabData(tests={'wbc': 9.0}))
result = run_patient_workflow(patient)
for e in result['execution_trace']:
    print(e.agent_name, e.status.value)
"
```

## Scenario 3 -- Symptoms only (missing data handled safely)

```bash
pytest tests/test_graph.py::test_symptoms_only_handles_missing_data_safely -v
```

Expected: `PASSED`, and no crash -- Lab and Radiology both show `SKIPPED`,
a `final_summary` is still produced.

## Scenario 4 -- Agent failure

```bash
pytest tests/test_graph.py::test_agent_failure_is_recorded_and_workflow_continues -v
```

Expected: `PASSED`. This forces `MockLabAgent(fail=True)` to raise, and
verifies:
- the error appears in `result["errors"]`
- the trace shows `laboratory` as `FAILED`
- the workflow still completes (Lab failure is non-critical)

## Scenario 5 -- Invalid Agent output

```bash
pytest tests/test_graph.py::test_invalid_agent_output_is_caught_by_schema_validation -v
```

Expected: `PASSED`. Forces `MockLabAgent(return_invalid=True)` to return a
malformed payload; schema validation must catch it (trace status
`INVALID_OUTPUT`), and it must never leak into `lab_result`.

## Run everything at once

```bash
pytest -v
```

Expected: `7 passed`.

## What each test proves

| Test | Proves |
|---|---|
| `test_full_workflow_runs_all_agents` | Full routing: every Agent runs when its data is available |
| `test_no_xray_skips_radiology` | Conditional routing: Radiology is skipped without an image |
| `test_symptoms_only_handles_missing_data_safely` | Missing-data handling: no crash, no fake data invented |
| `test_agent_failure_is_recorded_and_workflow_continues` | Agent failure handling: errors are recorded, not hidden |
| `test_invalid_agent_output_is_caught_by_schema_validation` | Schema validation rejects malformed Agent output |
| `test_end_to_end_state_has_all_major_sections` | End-to-end: the final state has every expected section |
