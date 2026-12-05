# Medora — Graduation Project Documentation

This directory contains the complete academic documentation, architecture diagrams, verification evidence, E2E screenshots, and presentation materials for **Medora — AI Hospital Multi-Agent System**.

## Navigation Index
| Document | Purpose |
| --- | --- |
| [01_PROJECT_OVERVIEW.md](01_PROJECT_OVERVIEW.md) | Introduction, problem statement, motivation, objectives, and scope |
| [02_SYSTEM_REQUIREMENTS.md](02_SYSTEM_REQUIREMENTS.md) | Functional and non-functional system requirements |
| [03_SYSTEM_ARCHITECTURE.md](03_SYSTEM_ARCHITECTURE.md) | Layered system design and technology stack |
| [04_MULTI_AGENT_WORKFLOW.md](04_MULTI_AGENT_WORKFLOW.md) | LangGraph `StateGraph` topology, 6 agent roles, and error handling |
| [05_RAG_AND_KNOWLEDGE_BASE.md](05_RAG_AND_KNOWLEDGE_BASE.md) | Qdrant ingestion, `source_register.json` provenance, embeddings, and retrieval |
| [06_CLINICAL_SCORING_AND_VERIFICATION.md](06_CLINICAL_SCORING_AND_VERIFICATION.md) | Deterministic HEART/PE/Sepsis scores, age boundaries, discordance, missing data |
| [07_RADIOLOGY_PIPELINE.md](07_RADIOLOGY_PIPELINE.md) | Image validation, `896px` preprocessing, Ollama `medgemma:4b` vision, and fallback |
| [08_BACKEND_AND_API.md](08_BACKEND_AND_API.md) | FastAPI application, middleware, authentication, and REST/SSE endpoints |
| [09_FRONTEND_DOCUMENTATION.md](09_FRONTEND_DOCUMENTATION.md) | React + Vite + Tailwind UI components and Nginx proxy |
| [10_INSTALLATION_AND_SETUP.md](10_INSTALLATION_AND_SETUP.md) | Docker Compose, local Python, and environment setup instructions |
| [11_TESTING_AND_EVALUATION.md](11_TESTING_AND_EVALUATION.md) | Testing methodology, `pytest` coverage, and clinical accuracy disclosure |
| [12_DEMO_GUIDE.md](12_DEMO_GUIDE.md) | Step-by-step live demonstration script and offline fallback plan |
| [13_KNOWN_LIMITATIONS.md](13_KNOWN_LIMITATIONS.md) | Technical, clinical, and operational constraints |
| [14_FUTURE_WORK.md](14_FUTURE_WORK.md) | Post-graduation engineering and clinical research roadmap |
| [15_GRADUATION_PRESENTATION.md](15_GRADUATION_PRESENTATION.md) | 15-slide graduation defense deck with speaker notes |
| [16_FINAL_VERIFICATION_REPORT.md](16_FINAL_VERIFICATION_REPORT.md) | Independent verification evidence, commands, and observed outputs |
| [17_GRADUATION_DELIVERY_REPORT.md](17_GRADUATION_DELIVERY_REPORT.md) | Final graduation delivery status and readiness assessments |

## Supporting Directories
- `diagrams/` — Mermaid architecture, workflow, RAG, sequence, and Docker deployment diagrams (`01_*.md` to `05_*.md`).
- `screenshots/` — End-to-end UI screenshots captured from the live frontend (`http://localhost:3000`).
