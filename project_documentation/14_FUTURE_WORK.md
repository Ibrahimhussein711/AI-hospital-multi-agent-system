# 14 · Future Work

1. **Clinical Validation Study**: Evaluate Medora's deterministic verification and LLM synthesis against de-identified retrospective benchmark datasets (e.g., MIMIC-IV / CheXpert) under physician adjudication.
2. **Dense Semantic Embeddings by Default**: Package `sentence-transformers` (or an Ollama `nomic-embed-text` embedder—already present in local Ollama!) into the Docker image for higher-recall semantic RAG retrieval.
3. **DICOM Pixel Decoding & Dedicated Vision Models**: Integrate `pydicom` windowing/normalization and GPU-accelerated multimodal MedGemma / chest X-ray classifiers for sub-second radiology inference.
4. **Distributed Rate Limiting & Persistence**: Replace the in-memory rate limiter with Redis and add PostgreSQL/FHIR persistence for longitudinal patient encounters and audit trails.
5. **Expanded Clinical Pathways**: Add deterministic calculators and verification rules for Stroke (NIHSS), Acute Kidney Injury (KDIGO), and Diabetic Ketoacidosis (DKA).
6. **EHR / HL7 FHIR Integration**: Expose SMART-on-FHIR / HL7v2 intake adapters for hospital interoperability.
