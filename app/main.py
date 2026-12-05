from __future__ import annotations

import time
import uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.deps import get_workflow
from app.api.routes import router as api_router
from app.config import get_settings
from app.logging_config import configure_logging, get_logger, request_id_var

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_json)
    logger = get_logger("app.startup")
    logger.info("Starting %s (environment=%s, demo_mode=%s)", settings.app_name, settings.environment, settings.demo_mode)
    # Warm the workflow (and its model/vector-store clients) at startup
    # rather than on the first request, so the first physician-facing
    # request isn't the one that pays for cold-start latency.
    wf = get_workflow()
    logger.info("Workflow ready.")

    # Auto-populate knowledge base if empty (e.g. fresh Qdrant container)
    try:
        if wf.rag_agent._retriever.knowledge_base_size() == 0:
            kb_dir = FRONTEND_DIR.parent / "data" / "knowledge_base"
            if kb_dir.exists():
                logger.info("Populating initial knowledge base from %s...", kb_dir)
                from app.rag.ingestion import ingest_path
                n = ingest_path(kb_dir, settings)
                logger.info("Knowledge base populated with %d chunk(s).", n)
    except Exception as exc:
        logger.warning("Could not auto-populate knowledge base: %s", exc)
    yield
    logger.info("Shutting down.")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        description=(
            "Modular medical multi-agent clinical decision-support prototype. "
            "NOT a diagnostic device — for physician-assistance / research/demo use only."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allow_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.middleware("http")(_request_id_middleware)
    app.middleware("http")(_rate_limit_middleware)

    app.include_router(api_router)

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger = get_logger("app.error")
        logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "An unexpected server error occurred. This has been logged."},
        )

    dist_dir = FRONTEND_DIR / "dist"
    if dist_dir.exists():
        assets_dir = dist_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        samples_dir = dist_dir / "samples"
        if samples_dir.exists():
            app.mount("/samples", StaticFiles(directory=str(samples_dir)), name="samples")

        @app.get("/medora-logo-dark.png", include_in_schema=False)
        def serve_logo_dark_png() -> FileResponse:
            logo_path = dist_dir / "medora-logo-dark.png"
            if not logo_path.exists():
                logo_path = FRONTEND_DIR / "public" / "medora-logo-dark.png"
            return FileResponse(str(logo_path))

        @app.get("/medora-logo.png", include_in_schema=False)
        def serve_logo_png() -> FileResponse:
            logo_path = dist_dir / "medora-logo.png"
            if not logo_path.exists():
                logo_path = FRONTEND_DIR / "public" / "medora-logo.png"
            return FileResponse(str(logo_path))

        @app.get("/medora-logo.jpg", include_in_schema=False)
        def serve_logo() -> FileResponse:
            logo_path = dist_dir / "medora-logo.jpg"
            if not logo_path.exists():
                logo_path = FRONTEND_DIR / "public" / "medora-logo.jpg"
            return FileResponse(str(logo_path))

        @app.get("/", include_in_schema=False)
        def serve_frontend() -> FileResponse:
            return FileResponse(str(dist_dir / "index.html"))
    elif FRONTEND_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

        @app.get("/", include_in_schema=False)
        def serve_frontend() -> FileResponse:
            return FileResponse(str(FRONTEND_DIR / "index.html"))

    return app


async def _request_id_middleware(request: Request, call_next):
    incoming = request.headers.get("x-request-id")
    request_id = incoming or uuid.uuid4().hex[:12]
    token = request_id_var.set(request_id)
    try:
        response = await call_next(request)
    finally:
        request_id_var.reset(token)
    response.headers["X-Request-Id"] = request_id
    return response


# --- naive in-memory sliding-window rate limiter -----------------------------
# Sufficient for a single-process demo/dev deployment. A production
# deployment behind multiple workers should use a shared store (e.g. Redis)
# instead — noted in docs/architecture.md.
_request_log: dict[str, deque] = defaultdict(deque)
_MAX_TRACKED_CLIENTS = 2048


def _prune_rate_limit_state(now: float) -> None:
    """Drop idle client keys so a long-running process does not grow forever."""
    if len(_request_log) < _MAX_TRACKED_CLIENTS:
        return
    stale = [key for key, entries in _request_log.items() if not entries or now - entries[-1] > 60]
    for key in stale:
        _request_log.pop(key, None)


async def _rate_limit_middleware(request: Request, call_next):
    settings = get_settings()
    limit = settings.rate_limit_per_minute
    if limit <= 0 or not request.url.path.startswith("/api/"):
        return await call_next(request)

    client_key = request.client.host if request.client else "unknown"
    now = time.time()
    _prune_rate_limit_state(now)
    window = _request_log[client_key]
    while window and now - window[0] > 60:
        window.popleft()

    if len(window) >= limit:
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={"detail": "Rate limit exceeded. Please retry shortly."},
        )

    window.append(now)
    return await call_next(request)


app = create_app()
