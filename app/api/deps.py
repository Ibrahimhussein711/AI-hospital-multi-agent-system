from __future__ import annotations

from functools import lru_cache

from fastapi import Depends, Header, HTTPException, status

from app.config import Settings, get_settings
from app.graph.workflow import ClinicalWorkflow


@lru_cache
def get_workflow() -> ClinicalWorkflow:
    # Built once per process. Model/vector-store clients are expensive to
    # construct (and the embedded Qdrant store holds a file lock), so a
    # single shared, thread-safe-by-convention instance is reused across
    # requests rather than rebuilt per-request.
    return ClinicalWorkflow(get_settings())


def require_api_key(x_api_key: str | None = Header(default=None),
                     settings: Settings = Depends(get_settings)) -> None:
    if settings.api_key and x_api_key != settings.api_key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or missing X-API-Key header.")
