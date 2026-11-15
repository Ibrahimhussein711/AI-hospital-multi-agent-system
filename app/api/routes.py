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

router = APIRouter(prefix="/api/v1", dependencies=[Depends(require_api_key)])


@router.get("/health", response_model=HealthResponse, tags=["system"])
def health(settings: Settings = Depends(get_settings), workflow: ClinicalWorkflow = Depends(get_workflow)) -> HealthResponse:
    try:
        kb_size = workflow.rag_agent._retriever.knowledge_base_size()  # noqa: SLF001 - read-only diagnostic
    except Exception:  # noqa: BLE001
        kb_size = None
    return HealthResponse(
        status="ok",
        demo_mode=settings.demo_mode,
        medgemma_backend=settings.medgemma_backend,
        knowledge_base_documents=kb_size,
    )


@router.post("/cases", response_model=CaseResponse, tags=["cases"])
def submit_case(submission: CaseSubmission, workflow: ClinicalWorkflow = Depends(get_workflow)) -> CaseResponse:
    """Run the full pipeline synchronously for a case with no imaging."""
    state = new_state(submission.patient)
    final_state = workflow.run(state)
    return _state_to_response(final_state)


@router.post("/cases/with-image", response_model=CaseResponse, tags=["cases"])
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
    final_state = workflow.run(state)
    return _state_to_response(final_state)


@router.post("/cases/stream", tags=["cases"])
async def submit_case_stream(submission: CaseSubmission, workflow: ClinicalWorkflow = Depends(get_workflow)):
    """Server-Sent Events stream of pipeline progress.

    Not part of the original project plan — added so the frontend can show
    each agent lighting up live instead of a single opaque spinner while the
    whole multi-agent run completes.
    """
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


@router.get("/knowledge-base/documents", tags=["knowledge_base"])
def list_knowledge_base_documents(
    workflow: ClinicalWorkflow = Depends(get_workflow),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    kb_dir = Path(__file__).resolve().parent.parent.parent / "data" / "knowledge_base"
    docs = []
    if kb_dir.exists():
        for f in sorted(kb_dir.iterdir()):
            if f.is_file() and f.suffix.lower() in {".md", ".txt", ".pdf"}:
                stat = f.stat()
                try:
                    content = f.read_text(encoding="utf-8", errors="ignore")
                    sections = [line.strip("# ").strip() for line in content.splitlines() if line.startswith("## ")]
                    preview = content[:300].strip()
                except Exception:
                    sections = []
                    preview = ""
                docs.append({
                    "filename": f.name,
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


@router.get("/knowledge-base/documents/{filename}", tags=["knowledge_base"])
def get_knowledge_base_document(filename: str) -> dict[str, Any]:
    kb_dir = (Path(__file__).resolve().parent.parent.parent / "data" / "knowledge_base").resolve()
    target = (kb_dir / filename).resolve()
    if not target.is_relative_to(kb_dir) or not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="Document not found")
    try:
        content = target.read_text(encoding="utf-8", errors="ignore")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not read document: {exc}") from exc
    return {
        "filename": target.name,
        "size_bytes": target.stat().st_size,
        "content": content,
    }


@router.post("/knowledge-base/documents/upload", tags=["knowledge_base"])
async def upload_knowledge_base_document(
    file: UploadFile = File(...),
    workflow: ClinicalWorkflow = Depends(get_workflow),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    if not file.filename.endswith((".md", ".txt", ".pdf")):
        raise HTTPException(status_code=400, detail="Only .md, .txt, and .pdf files are supported.")
    kb_dir = (Path(__file__).resolve().parent.parent.parent / "data" / "knowledge_base").resolve()
    kb_dir.mkdir(parents=True, exist_ok=True)
    target = (kb_dir / file.filename).resolve()
    if not target.is_relative_to(kb_dir):
        raise HTTPException(status_code=400, detail="Invalid filename")

    content = await file.read()
    target.write_bytes(content)

    from app.rag.ingestion import ingest_path
    upserted = ingest_path(kb_dir, settings)
    try:
        kb_size = workflow.rag_agent._retriever.knowledge_base_size()
    except Exception:
        kb_size = upserted

    return {
        "status": "ok",
        "filename": file.filename,
        "upserted_chunks": upserted,
        "total_chunks": kb_size,
    }


def _json_safe(update: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in update.items() if not k.startswith("_")}


def _state_to_response(state: dict[str, Any]) -> CaseResponse:
    return CaseResponse(
        case_id=state.get("case_id", "unknown"),
        triage_result=state.get("triage_result"),
        lab_result=state.get("lab_result"),
        radiology_result=state.get("radiology_result"),
        clinical_reasoning=state.get("clinical_reasoning"),
        rag_result=state.get("rag_result"),
        final_response=state.get("final_response"),
        trace=state.get("trace", []),
        errors=state.get("errors", []),
    )
