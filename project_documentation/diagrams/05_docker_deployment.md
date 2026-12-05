# Docker Deployment Architecture

```mermaid
flowchart LR
    Host["Host Machine<br/>Windows / Linux"]
    Browser["Browser<br/>http://localhost:3000"]

    subgraph Docker["Docker Compose Network (medora)"]
        FE["medora-frontend<br/>nginx:alpine (:3000 -> :80)<br/>proxy_read_timeout 300s<br/>client_max_body_size 15M"]
        APP["medora-app<br/>python:3.12-slim (:8000)<br/>FastAPI + LangGraph"]
        QD["medora-qdrant<br/>qdrant/qdrant:v1.12.4 (:6333)<br/>Volume: qdrant_storage"]
        FE -->|"/api/ proxy"| APP
        APP -->|"QDRANT_URL=http://medora-qdrant:6333"| QD
    end

    OllamaHost["Host Ollama Service<br/>(:11434 · medgemma:4b)"]
    GroqCloud["Groq Cloud API<br/>(HTTPS)"]

    Browser --> FE
    APP -->|"host.docker.internal:11434"| OllamaHost
    APP -->|"GROQ_API_KEY"| GroqCloud
```
