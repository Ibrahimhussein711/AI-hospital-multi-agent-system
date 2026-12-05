# Six-Agent LangGraph Workflow

```mermaid
flowchart TD
    START(["START<br/>ClinicalState"]) --> T["triage<br/>(TriageAgent)"]
    START --> L["lab<br/>(LabAgent)"]
    START --> R["radiology<br/>(RadiologyAgent)"]

    T -->|"triage_result + trace/errors"| CR["reasoning<br/>(ClinicalReasoningAgent + Evaluator)"]
    L -->|"lab_result + trace/errors"| CR
    R -->|"radiology_result + trace/errors"| CR

    CR -->|"clinical_reasoning + deterministic_scores +<br/>discordance_analysis + missing_pathway_data"| MR["medical_rag<br/>(MedicalRagAgent)"]
    MR -->|"rag_result + rag_context + evidence_citations"| F["final<br/>(FinalAgent)"]
    F -->|"final_response + sbar_handoff"| END(["END"])
```
