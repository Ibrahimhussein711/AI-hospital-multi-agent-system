# 01 · Project Overview

## 1. Introduction
**Medora — AI Hospital Multi-Agent System** is an investigational clinical decision-support (CDS) platform designed to assist physicians during acute patient intake and triage. Rather than relying on a single monolithic prompt, Medora decomposes clinical evaluation into six specialized software agents orchestrated via **LangGraph**, reinforced by deterministic Python clinical calculators, clinical verification guardrails, and a **Qdrant** Retrieval-Augmented Generation (RAG) knowledge base.

## 2. Problem Statement
Emergency and acute-care clinicians face high cognitive load when synthesizing heterogeneous data—chief complaints, vital signs, laboratory biomarkers, diagnostic imaging, and evolving clinical guidelines—under time pressure. Single-LLM prototypes frequently suffer from:
1. **Arithmetic & scoring hallucinations** (e.g., miscalculating HEART, Wells PE, or NEWS2 scores).
2. **Fabricated missing values** (guessing ECG or Troponin scores when data is absent).
3. **Opaque reasoning** without source-attributed guideline citations.
4. **Fragile external API dependencies** that fail when cloud inference or local models are unavailable.

## 3. Motivation
Combining **deterministic clinical logic** (for reference-range checks, risk scoring, age-boundary enforcement, and discordance detection) with **specialized LLM/VLM agents** and **governance-filtered RAG** provides structured, auditable, clinician-facing decision support while preserving strict human-in-the-loop oversight.

## 4. Objectives and Scope
- **Multi-Agent Orchestration**: Execute Triage, Laboratory, and Radiology in parallel, followed sequentially by Clinical Reasoning, Medical RAG, and Final Synthesis.
- **Deterministic Clinical Safety**: Compute 11 clinical scores and safety checks in pure Python without LLM arithmetic.
- **Multimodal Imaging Support**: Validate PNG/JPEG/DICOM uploads and analyze X-ray/CT images via local Ollama `medgemma:4b` vision with metadata fallback.
- **Evidence-Linked Output**: Retrieve approved guideline chunks from Qdrant with `source_register.json` provenance and generate an executive summary plus SBAR handoff.
- **Zero-Setup Reproducibility**: Support both live cloud/local inference (`Groq` + `Ollama` + `Qdrant`) and offline deterministic `DEMO_MODE=true`.

> [!IMPORTANT]
> Medora is an academic graduation prototype for decision-support research and demonstration. It is **not** clinically validated or approved for autonomous diagnosis or real patient care.
