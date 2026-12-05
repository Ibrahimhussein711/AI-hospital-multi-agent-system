# RAG Ingestion and Retrieval Pipeline

```mermaid
flowchart LR
    subgraph Ingestion["Ingestion (app/rag/ingestion.py)"]
        KB["data/knowledge_base/<br/>(.md, .txt, .pdf)"]
        Reg["00_Source_Register/<br/>source_register.json"]
        Chunk["Heading-Aware Chunker<br/>(app/rag/chunking.py)"]
        Emb1["Embedder<br/>(DemoHashingEmbedder /<br/>SentenceTransformers)"]
        Upsert["QdrantStore.upsert()<br/>(Deterministic UUIDv5 IDs)"]
        KB --> Chunk
        Reg -->|"Provenance Metadata"| Chunk
        Chunk --> Emb1 --> Upsert
    end

    Qdrant[("Qdrant Collection<br/>medical_knowledge")]
    Upsert --> Qdrant

    subgraph Retrieval["Retrieval (app/rag/retriever.py)"]
        Query["Clinical Reasoning Query"]
        Emb2["Embed Query Vector"]
        Filter["Metadata Filter<br/>(governance_status='approved',<br/>condition, allowed_agents)"]
        Hits["Top-K Provenance Chunks"]
        Synth["Qwen Synthesis +<br/>EvidenceRef Enrichment"]
        Query --> Emb2 --> Filter <--> Qdrant
        Filter --> Hits --> Synth
    end
```
