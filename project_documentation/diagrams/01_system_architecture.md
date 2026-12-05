# High-Level System Architecture

```mermaid
flowchart TB
    User["Clinician / Browser UI<br/>(React + Vite + Tailwind)"]
    Nginx["Nginx Reverse Proxy<br/>(:3000 -> /api/ -> :8000)"]
    API["FastAPI Application<br/>(app/main.py + app/api/routes.py)"]
    LG["LangGraph StateGraph<br/>(app/graph/workflow.py)"]

    subgraph Parallel["Parallel Intake Agents"]
        Triage["TriageAgent<br/>(Groq / Demo)"]
        Lab["LabAgent<br/>(Rules + Groq / Demo)"]
        Rad["RadiologyAgent<br/>(Pillow + Ollama MedGemma / Fallback)"]
    end

    subgraph Sequential["Sequential Synthesis & Verification"]
        Reason["ClinicalReasoningAgent<br/>+ Deterministic Evaluator"]
        RAG["MedicalRagAgent<br/>(Qdrant + Qwen)"]
        Final["FinalAgent<br/>(Executive Summary + SBAR)"]
    end

    Qdrant[("Qdrant Vector DB<br/>(:6333 / Embedded)")]
    Groq["Groq Cloud API<br/>(openai/gpt-oss-120b & qwen/qwen3.8-27b)"]
    Ollama["Local Ollama Server<br/>(medgemma:4b Vision)"]

    User --> Nginx --> API --> LG
    LG --> Triage & Lab & Rad
    Triage & Lab & Rad --> Reason --> RAG --> Final
    RAG <--> Qdrant
    Triage & Lab & Reason <--> Groq
    RAG & Final <--> Groq
    Rad <--> Ollama
```
