# AI Hospital Management -- Orchestration & Integration Layer

Ibrahim's part of the graduation project: a complete, working LangGraph
Coordinator/Supervisor for the AI Hospital Management multi-agent system,
usable **today** with Mock Agents, and designed so the other five
teammates' real Agents can be dropped in later without any Coordinator
rewrite.

See `docs/ARCHITECTURE.md` for the full design, `docs/AGENT_INTEGRATION.md`
for how teammates plug in real Agents, `docs/TESTING.md` for a manual
testing checklist, and `docs/GIT_WORKFLOW.md` for the team Git process.

## Setup

```bash
pip install -r requirements.txt --break-system-packages
```

## Run the tests

```bash
# Run all tests
pytest

# Run Coordinator tests only, verbose
pytest tests/test_graph.py -v
```

Expected: `7 passed`.

## Run the demo

```bash
python demo.py
```

Runs one complete fake patient case (symptoms + lab + x-ray) through the
Coordinator using Mock Agents end-to-end, and prints the workflow steps,
execution trace, and final Physician Case Summary.

---

# HOW IBRAHIM TESTS HIS WORK RIGHT NOW

1. **Exact setup command:**
   ```bash
   cd ai_hospital_orchestrator
   pip install -r requirements.txt --break-system-packages
   ```

2. **Exact test command:**
   ```bash
   pytest -v
   ```
   Expected output: `7 passed` (6 scenario tests + 1 sanity check on the
   default Mock bundle).

3. **Exact demo command:**
   ```bash
   python demo.py
   ```

4. **What successful output should look like:** every workflow step marked
   `✓` (Triage, Laboratory, Radiology, Clinical Reasoning, Medical RAG,
   Final Summary), an execution trace listing each Agent's status/duration,
   a Final Physician Summary section, and a closing `WORKFLOW COMPLETED`.

5. **How to test the no-X-ray scenario:**
   ```bash
   pytest tests/test_graph.py::test_no_xray_skips_radiology -v
   ```
   Proves Radiology is never called (`radiology_result is None`, trace shows
   `SKIPPED`, never `SUCCESS`) when no imaging data is supplied.

6. **How to test an Agent failure:**
   ```bash
   pytest tests/test_graph.py::test_agent_failure_is_recorded_and_workflow_continues -v
   ```
   Forces the Lab Agent to raise; proves the error is recorded in
   `state["errors"]`, the trace shows `FAILED`, and the workflow still
   completes (per the defined non-critical-failure policy).

7. **How to test invalid Agent output:**
   ```bash
   pytest tests/test_graph.py::test_invalid_agent_output_is_caught_by_schema_validation -v
   ```
   Forces the Lab Agent to return a malformed payload; proves Pydantic
   schema validation catches it (trace shows `INVALID_OUTPUT`) and it never
   leaks into `state["lab_result"]`.

8. **What each test proves:** see the table at the bottom of
   `docs/TESTING.md`.

**The real Agents do not exist yet -- every one of the above runs entirely
on Mock Agents, proving the Coordinator/Orchestration/Integration layer
works correctly today.**
