# 12 · Graduation Demonstration Guide

## 1. Pre-Demo Checklist
1. Ensure Docker Desktop is running.
2. Start the stack:
   ```bash
   docker-compose up -d
   ```
3. (For live X-ray/CT vision) Ensure Ollama is running on the host with `medgemma:4b` available (`ollama list`).
4. Verify all 3 containers are healthy:
   ```bash
   docker ps
   curl http://localhost:8000/api/v1/health
   ```
5. Open **`http://localhost:3000`** in Chrome/Edge and confirm the header pill reads **`All Agents Active`** and **`Clinical Docs 55`**.

## 2. Live Demonstration Walkthrough
1. **Standard Multi-Agent Case (Fast SSE Stream, ~3–5s)**:
   - Click **`Acute Coronary Syndrome`** in the Presets Bar.
   - Show the auto-populated demographics, symptoms, vitals, and cardiac biomarkers (`Troponin I 2.8`, `CK-MB 32.0`).
   - Click **`Run Multi-Agent Clinical Analysis`** and highlight the live cardiac ECG pulse monitor and 6-node `PipelineRail` progression.
   - Walk through the output tabs:
     - **Action Plan**: Urgency banner, executive summary, key findings, clinician next steps, and guideline evidence citations.
     - **Risk Scores**: Deterministic `HEART Score`, `qSOFA`, `SIRS`, `NEWS2`.
     - **SBAR Handoff**: Structured Situation, Background, Assessment, Recommendation + Copy/Download.
     - **Verification & Safety**: Age boundary check, discordance analysis, missing data warnings (e.g. missing 12-lead ECG).
2. **Multimodal Radiology Case (`IMG` Preset, ~40–60s when warm)**:
   - Click **`Pneumonia (Chest X-Ray)`** (`IMG` badge).
   - Point out `Attached: pneumonia_cxr.jpg` in Step `06 Diagnostic Imaging`.
   - Run analysis and open the **Radiology** tab to show pixel-based findings from `medgemma-ollama (medgemma:4b)`.
3. **Knowledge Base & Governance Inspection**:
   - Click **`Clinical Docs 55`** in the navbar to browse indexed guidelines and demonstrate uploading a `.md`/`.txt`/`.pdf` document.

## 3. Fallback Demo Plan (If Internet / Groq / Ollama Is Unavailable)
- Set `DEMO_MODE=true` and `MEDGEMMA_BACKEND=demo` in `.env` (or remove `.env`) and restart `docker-compose up -d app`.
- The full 6-agent pipeline, deterministic scoring, Qdrant RAG, SSE streaming, and UI operate 100% offline with deterministic heuristics.
- **Stop Application**: `docker-compose down`
