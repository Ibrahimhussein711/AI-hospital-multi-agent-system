# Agents

Each agent lives in `app/agents/<name>/` with three files: `schemas.py`
(Pydantic input/output contracts), `prompts.py` (prompt templates), and
`agent.py` (the `BaseAgent` subclass). This document covers what each one
does and its known error modes.

## Triage (`app/agents/triage`)

Given symptoms, vitals, and history, produces:
`urgency` (`emergency`/`urgent`/`non_urgent`), matched `red_flags`,
`missing_information`, `reasoning`, and a `confidence` score.

**Errors:** `EMPTY_INPUT` (no symptoms and no free-text notes),
`MODEL_UNAVAILABLE` (recoverable, retried), `MALFORMED_MODEL_OUTPUT`,
`VALIDATION_ERROR` (model returned JSON that doesn't match the schema —
e.g. an invalid urgency value).

## Lab (`app/agents/lab`)

Deliberately hybrid: reference-range classification (high/low/normal/
unknown) is **deterministic Python**, not model-generated — a model
should never be asked to do arithmetic comparisons it can get wrong.
`DEFAULT_REFERENCE_RANGES` in `agent.py` provides a small illustrative
table used only when a result doesn't include its own `reference_range`.
MedGemma is only invoked for *contextual interpretation* of already-
classified abnormal findings, and is skipped entirely (no model call) if
every result is normal — both a latency optimization and a way to keep
model involvement to where it adds value.

**Errors:** same shape as Triage. No lab results provided is a valid
`success` (not an error) with an empty findings list.

## Radiology (`app/agents/radiology`)

Validates an uploaded image (`app/agents/radiology/preprocessing.py`:
size limit, content-type allowlist, and — if Pillow is installed —
actually opening it to confirm it's a real image) before calling a model.
No imaging ordered for the case is a valid `success` with
`image_present: false`.

**Demo-mode caveat:** the demo backend does not have pixel access (it's a
text-only rule engine); `_run_model` in `agent.py` therefore returns a
conservative, clearly-labelled placeholder finding rather than a fake
diagnosis.

**Real mode:** when `DEMO_MODE=false`, the agent uses Ollama MedGemma vision
(`OLLAMA_RADIOLOGY_MODEL`, default `medgemma:4b`) with a 240-second timeout.
This is currently the only real image-understanding backend. If Ollama is
unavailable, the agent falls back to the text/demo path and reports the
failure in `errors` rather than inventing a finding.

**Errors:** `UNSUPPORTED_MEDIA_TYPE` (empty file, over 10MB, wrong content
type, or unreadable by Pillow), `MODEL_UNAVAILABLE`, `MALFORMED_MODEL_OUTPUT`,
plus the standard model-call errors.

## Clinical Reasoning (`app/agents/clinical_reasoning`)

Synthesizes Triage + Lab + Radiology into `key_findings`,
`supporting_evidence`, `conflicting_information`, `missing_information`,
and a `clinical_reasoning` narrative. Returns `status: partial` (not
`error`) whenever one of the three upstream results is missing — a
degraded-but-usable outcome, since a case with no imaging is entirely
normal.

**Errors:** `EMPTY_INPUT` only if *all three* upstream results are
missing.

## Medical RAG (`app/agents/medical_rag`)

Builds a retrieval query from the clinical reasoning's key findings +
patient symptoms, retrieves the top-k matching passages from the Qdrant
knowledge base (`app/rag/`), then asks Qwen to synthesize a short,
source-attributed note on how the evidence relates to the reasoning.
Returns `status: partial` if the knowledge base has nothing relevant.

**Errors:** `RETRIEVAL_FAILED` (recoverable — e.g. the vector store is
temporarily unreachable), `MODEL_UNAVAILABLE`.

## Final Agent (`app/agents/final`)

Produces the physician-facing `FinalSummary`: `summary`, `key_findings`,
`evidence` (source + score), `uncertainties`, and
`recommended_next_steps_for_clinician_review` — explicitly framed as
next steps *for the clinician*, never instructions to the patient. Always
carries a fixed `disclaimer` field.

**Errors:** `EMPTY_INPUT` if clinical reasoning wasn't produced,
`MALFORMED_MODEL_OUTPUT`/`VALIDATION_ERROR` if the model's JSON doesn't
match `FinalSummary`.

## Extending an agent to a real model

Every agent depends only on a small client interface
(`MedGemmaClient.generate`/`generate_json`, or `QwenClient.generate`) —
never on a specific backend. To point Triage/Lab/Radiology/Reasoning at a
real model, set `MEDGEMMA_BACKEND` in `.env` (see `docs/setup.md`); no
agent code changes are needed. To wire in a dedicated radiology CV model
instead of multimodal MedGemma, replace the body of
`RadiologyAgent._run_model` — the validation, error handling, and
LangGraph wiring around it stay the same.
