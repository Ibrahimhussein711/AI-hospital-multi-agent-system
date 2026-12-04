from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import ValidationError

from app.api.deps import get_workflow, require_api_key
from app.api.schemas import CaseResponse, CaseSubmission, HealthResponse
from app.config import Settings, get_settings
from app.graph.workflow import ClinicalWorkflow
from app.logging_config import get_logger
from app.schemas.clinical_state import PatientInput, new_state

logger = get_logger(__name__)

# `/health` stays public so container health checks and the dashboard's
# status poll keep working even when API_KEY is configured. Every other
# route opts into `require_api_key` individually.
router = APIRouter(prefix="/api/v1")

# Knowledge-base uploads are read fully into memory and written to disk, so
# cap their size to keep a single request from exhausting memory/disk.
MAX_KB_UPLOAD_BYTES = 10 * 1024 * 1024


@router.get("/health", response_model=HealthResponse, tags=["system"])
def health(settings: Settings = Depends(get_settings), workflow: ClinicalWorkflow = Depends(get_workflow)) -> HealthResponse:
    try:
        kb_size = workflow.rag_agent._retriever.knowledge_base_size()  # noqa: SLF001 - read-only diagnostic
    except Exception:  # noqa: BLE001
        kb_size = None
    # `medgemma_backend` is only the configured value; the active clients
    # show what is really used (e.g. "medgemma-demo-heuristic" when the
    # configured backend is "groq" but no GROQ_API_KEY is set).
    return HealthResponse(
        status="ok",
        demo_mode=settings.demo_mode,
        medgemma_backend=settings.medgemma_backend,
        active_agent_model=getattr(workflow.triage_agent._client, "name", None),  # noqa: SLF001
        active_synthesis_model=getattr(workflow.final_agent._client, "name", None),  # noqa: SLF001
        knowledge_base_documents=kb_size,
    )


@router.post("/cases", response_model=CaseResponse, tags=["cases"], dependencies=[Depends(require_api_key)])
def submit_case(submission: CaseSubmission, workflow: ClinicalWorkflow = Depends(get_workflow)) -> CaseResponse:
    """Run the full pipeline synchronously for a case with no imaging."""
    state = new_state(submission.patient)
    final_state = workflow.run(state)
    return _state_to_response(final_state)


@router.post("/cases/with-image", response_model=CaseResponse, tags=["cases"], dependencies=[Depends(require_api_key)])
async def submit_case_with_image(
    patient: str = Form(..., description="JSON-encoded PatientInput"),
    image: UploadFile = File(...),
    workflow: ClinicalWorkflow = Depends(get_workflow),
) -> CaseResponse:
    try:
        patient_obj = PatientInput.model_validate(json.loads(patient))
    except (json.JSONDecodeError, ValidationError) as exc:
        raise HTTPException(status_code=422, detail=f"Invalid patient payload: {exc}") from exc

    patient_obj.has_imaging = True
    image_bytes = await image.read()
    state = new_state(patient_obj, image_bytes=image_bytes, image_content_type=image.content_type)
    import anyio

    final_state = await anyio.to_thread.run_sync(workflow.run, state)
    return _state_to_response(final_state)


@router.post("/cases/stream", tags=["cases"], dependencies=[Depends(require_api_key)])
async def submit_case_stream(submission: CaseSubmission, workflow: ClinicalWorkflow = Depends(get_workflow)):
    """Server-Sent Events stream of pipeline progress."""
    state = new_state(submission.patient)

    def event_stream():
        try:
            for step in workflow.stream(state):
                for node_name, update in step.items():
                    payload = {"node": node_name, "update": _json_safe(update)}
                    yield f"data: {json.dumps(payload)}\n\n"
            yield f"event: done\ndata: {{}}\n\n"
        except Exception as exc:  # noqa: BLE001
            logger.exception("Error while streaming case %s", submission.patient.case_id)
            yield f"event: error\ndata: {json.dumps({'message': str(exc)})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.get("/knowledge-base/documents", tags=["knowledge_base"], dependencies=[Depends(require_api_key)])
def list_knowledge_base_documents(
    workflow: ClinicalWorkflow = Depends(get_workflow),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    kb_dir = Path(__file__).resolve().parent.parent.parent / "data" / "knowledge_base"
    docs = []

    # Load register
    reg_file = kb_dir / "00_Source_Register" / "source_register.json"
    register_map = {}
    if reg_file.is_file():
        try:
            reg_data = json.loads(reg_file.read_text(encoding="utf-8"))
            for doc in reg_data.get("documents", []):
                if doc.get("file_name"):
                    register_map[doc["file_name"]] = doc
                if doc.get("doc_id"):
                    register_map[doc["doc_id"]] = doc
        except Exception:
            pass

    if kb_dir.exists():
        # Search all folders recursively, excluding registers and superseded archives
        for f in sorted(kb_dir.rglob("*")):
            if f.is_file() and f.suffix.lower() in {".md", ".txt", ".pdf"}:
                if "00_Source_Register" in str(f) or "99_Superseded_Archive" in str(f):
                    continue
                stat = f.stat()
                try:
                    content = f.read_text(encoding="utf-8", errors="ignore")
                    sections = [line.strip("# ").strip() for line in content.splitlines() if line.startswith("## ")]
                    preview = content[:300].strip()
                except Exception:
                    sections = []
                    preview = ""

                reg_info = register_map.get(f.name, {})

                docs.append({
                    "filename": f.name,
                    "rel_path": str(f.relative_to(kb_dir)).replace("\\", "/"),
                    "doc_id": reg_info.get("doc_id", f.stem.upper()),
                    "issuing_organization": reg_info.get("issuing_organization", "Medical Authority"),
                    "guideline_version": reg_info.get("guideline_version", "1.0"),
                    "publication_year": reg_info.get("publication_year", 2026),
                    "governance_status": reg_info.get("governance_status", "approved"),
                    "condition": reg_info.get("condition", "General"),
                    "document_type": reg_info.get("document_type", "guideline"),
                    "source_url": reg_info.get("source_url", ""),
                    "sha256": reg_info.get("sha256", ""),
                    "size_bytes": stat.st_size,
                    "modified_at": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
                    "sections": sections,
                    "preview": preview,
                })

    try:
        kb_size = workflow.rag_agent._retriever.knowledge_base_size()
    except Exception:
        kb_size = len(docs)

    return {
        "documents": docs,
        "total_chunks": kb_size,
        "collection_name": settings.qdrant_collection,
        "embedding_model": settings.embedding_model_id,
    }


@router.get("/knowledge-base/documents/{filename:path}", tags=["knowledge_base"], dependencies=[Depends(require_api_key)])
def get_knowledge_base_document(filename: str) -> dict[str, Any]:
    kb_dir = (Path(__file__).resolve().parent.parent.parent / "data" / "knowledge_base").resolve()
    target = (kb_dir / filename).resolve()

    # If direct resolution fails, search recursively
    if not (target.is_relative_to(kb_dir) and target.exists() and target.is_file()):
        matches = [f for f in kb_dir.rglob(Path(filename).name) if f.is_file()]
        if matches:
            target = matches[0]
        else:
            raise HTTPException(status_code=404, detail="Document not found")

    try:
        content = target.read_text(encoding="utf-8", errors="ignore")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not read document: {exc}") from exc
    return {
        "filename": target.name,
        "rel_path": str(target.relative_to(kb_dir)).replace("\\", "/"),
        "size_bytes": target.stat().st_size,
        "content": content,
    }


@router.post("/knowledge-base/documents/upload", tags=["knowledge_base"], dependencies=[Depends(require_api_key)])
async def upload_knowledge_base_document(
    file: UploadFile = File(...),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    if not file.filename.endswith((".md", ".txt", ".pdf")):
        raise HTTPException(status_code=400, detail="Only .md, .txt, and .pdf files are supported.")
    kb_dir = (Path(__file__).resolve().parent.parent.parent / "data" / "knowledge_base").resolve()
    kb_dir.mkdir(parents=True, exist_ok=True)
    target = (kb_dir / file.filename).resolve()
    if not target.is_relative_to(kb_dir):
        raise HTTPException(status_code=400, detail="Invalid filename")

    content = await file.read(MAX_KB_UPLOAD_BYTES + 1)
    if len(content) > MAX_KB_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum size is {MAX_KB_UPLOAD_BYTES // (1024 * 1024)} MB.",
        )
    if not content.strip():
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    target.write_bytes(content)

    from app.rag.ingestion import ingest_path
    upserted, kb_size = ingest_path(kb_dir, settings, return_total=True)

    return {
        "status": "ok",
        "filename": file.filename,
        "upserted_chunks": upserted,
        "total_chunks": kb_size,
    }


def _json_safe(update: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in update.items() if not k.startswith("_")}


def _state_to_response(state: dict[str, Any]) -> CaseResponse:
    # Try extracting from top-level or from reasoning/final data
    reasoning_data = (state.get("clinical_reasoning") or {}).get("data") or {}
    final_data = (state.get("final_response") or {}).get("data") or {}

    det_scores = state.get("deterministic_scores") or reasoning_data.get("deterministic_scores")
    disc_analysis = state.get("discordance_analysis") or reasoning_data.get("discordance_analysis")
    missing_data = state.get("missing_pathway_data") or reasoning_data.get("missing_pathway_data")
    sbar = state.get("sbar_handoff") or final_data.get("sbar_handoff")
    ev_cites = state.get("evidence_citations") or state.get("rag_context") or final_data.get("evidence")

    return CaseResponse(
        case_id=state.get("case_id", "unknown"),
        triage_result=state.get("triage_result"),
        lab_result=state.get("lab_result"),
        radiology_result=state.get("radiology_result"),
        clinical_reasoning=state.get("clinical_reasoning"),
        rag_result=state.get("rag_result"),
        final_response=state.get("final_response"),
        deterministic_scores=det_scores,
        discordance_analysis=disc_analysis,
        missing_pathway_data=missing_data,
        evidence_citations=ev_cites,
        sbar_handoff=sbar,
        trace=state.get("trace", []),
        errors=state.get("errors", []),
    )
