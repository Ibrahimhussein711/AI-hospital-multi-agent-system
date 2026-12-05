# 06 · Clinical Scoring and Verification

## 1. Deterministic Scoring Modules (`app/clinical_scores/`)
All clinical risk scores are computed deterministically in Python—never by an LLM—inside `run_clinical_pathway_evaluation()` (`app/clinical_verification/evaluator.py`):

| Pathway | Score / Criterion | Module | Safety Rules |
| --- | --- | --- | --- |
| **ACS** | **HEART Score** (`0–10`) | `heart_score.py` | Refuses to compute total score (`status="incomplete"`) if ECG, Troponin, or Age is missing. |
| **PE** | **Wells PE**, **PERC Rule**, **YEARS Algorithm**, **Age-Adjusted D-Dimer**, **2026 AHA PE Category (A–E)** | `pe_pathway.py` | PERC is gated to low pretest probability (`Wells < 2.0`). 2026 AHA PE Category is marked **provisional** unless PE is confirmed on CTPA/V-Q/US. |
| **Sepsis** | **qSOFA**, **SIRS**, **NEWS2**, **Sepsis-3**, **Septic Shock** | `sepsis_pathway.py` | Explicitly notes `qSOFA >= 2` is an adverse-outcome indicator, **not** diagnostic of sepsis; Septic Shock requires dual criteria (vasopressors + lactate > 2.0 mmol/L despite fluids). |

## 2. Clinical Verification Engines (`app/clinical_verification/`)
- **Age Boundary Checker (`age_boundary_checker.py`)**: Blocks/flags adult-only pathways (`ACS`, `PE`) when `age < 18` and applies NICE NG253 age thresholds for Sepsis (`>= 16`). Flags missing age as a governance directive.
- **Discordance Detector (`discordance_detector.py`)**: Differentiates **expected clinical discordance** (e.g., normal Chest X-ray in acute PE; hyperacute chest pain with initially normal troponin) from **true factual contradictions** (e.g., severe hypoxia vs. documented normal respiratory status).
- **Missing Data Engine (`missing_data_engine.py`)**: Identifies pathway-conditional missing workup items (e.g., 12-lead ECG / Troponin for chest pain; D-dimer / CTPA for suspected PE; Lactate / BP for suspected sepsis) without fabricating values.
