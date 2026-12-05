# 09 · Frontend Documentation

## 1. Architecture (`frontend/src/`)
Built with **React 18**, **Vite 5.4**, **Tailwind CSS**, and **Lucide React** icons.

| Component | Responsibility |
| --- | --- |
| `App.jsx` | Global state (`theme`, `health` polling every 8s, `formData`, `stages`, `finalState`), preset image fetching, SSE streaming & multipart image submission. |
| `api.js` | `apiFetch()` helper injecting `X-API-Key` when `VITE_API_KEY` is configured. |
| `SplashScreen.jsx` | Adaptive dark/light animated Medora splash transition on initial load. |
| `Navbar.jsx` | Brand header, Knowledge Base modal trigger (`Clinical Docs`), live system status pill, theme toggle, and reset button. |
| `PresetsBar.jsx` | 8 one-click clinical presets: 4 standard (`ACS`, `PE`, `Sepsis`, `Routine URI`) + 4 `IMG` presets with bundled X-ray/CT files (`pneumonia_cxr.jpg`, `pe_ctpa.jpg`, `pneumothorax_cxr.png`, `stroke_ct_head.jpg`). |
| `PipelineRail.jsx` | 6-node live status rail (`triage`, `lab`, `radiology`, `clinical_reasoning`, `medical_rag`, `final`). |
| `PatientForm.jsx` | 6-step clinical intake form (Demographics, Symptoms, Vitals Matrix, History/Notes, Lab Biomarkers, Diagnostic Imaging with attached file badge). |
| `ResultsPanel.jsx` | Live cardiac ECG pulse monitor while analyzing; tabbed output (`Action Plan`, `Risk Scores`, `SBAR Handoff`, `Verification & Safety`, `Triage`, `Laboratory`, `Radiology`, `Medical RAG`) + copy/export actions. |
| `KnowledgeBaseModal.jsx` | Browse indexed KB documents, inspect sections/previews, and upload new `.md`/`.txt`/`.pdf` protocols. |

## 2. Production Proxy (`frontend/nginx.conf`)
- Serves static bundle from `/usr/share/nginx/html` on port `80` (mapped to host `3000`).
- Proxies `/api/` to `http://medora-app:8000/api/` with `proxy_read_timeout 300s`, `proxy_send_timeout 300s`, and `client_max_body_size 15M`.
