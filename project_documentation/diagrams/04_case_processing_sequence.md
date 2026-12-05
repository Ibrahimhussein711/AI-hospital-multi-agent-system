# Patient Case Processing Sequence

```mermaid
sequenceDiagram
    autonumber
    actor Clinician
    participant UI as React Frontend
    participant API as FastAPI (/api/v1/cases*)
    participant WF as ClinicalWorkflow (LangGraph)
    participant Agents as Triage / Lab / Radiology
    participant Eval as Clinical Verification Evaluator
    participant Qdrant as Qdrant + MedicalRagAgent
    participant Final as FinalAgent (Qwen)

    Clinician->>UI: Submit patient parameters (+ optional X-ray/CT)
    UI->>API: POST /cases/stream (or /cases/with-image)
    API->>WF: new_state(patient, image_bytes)
    par Parallel Stage
        WF->>Agents: Run TriageAgent, LabAgent, RadiologyAgent
        Agents-->>WF: AgentResult(status, data, model_used)
    end
    WF->>Eval: run_clinical_pathway_evaluation()
    Eval-->>WF: 11 deterministic scores + age/discordance/missing data
    WF->>Agents: ClinicalReasoningAgent LLM synthesis
    WF->>Qdrant: MedicalRagAgent.retrieve(approved guidelines)
    Qdrant-->>WF: Top-K chunks with source_register metadata
    WF->>Final: Generate FinalSummary + SBARHandoff
    Final-->>API: Final ClinicalState
    API-->>UI: SSE events / JSON CaseResponse
    UI-->>Clinician: Render Action Plan, Scores, SBAR, Verification, Evidence
```
