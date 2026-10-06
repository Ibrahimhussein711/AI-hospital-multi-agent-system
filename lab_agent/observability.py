from __future__ import annotations
from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, Field

class ModelStatus(BaseModel):
    model_requested: bool = False
    model_name: Optional[str] = None
    model_used: bool = False
    model_succeeded: bool = False
    fallback_used: bool = False
    error_code: Optional[str] = None
    error: Optional[str] = None
    request_duration: Optional[float] = None
    warnings: list[str] = Field(default_factory=list)

class AnalysisTrace(BaseModel):
    start_time: datetime
    finish_time: Optional[datetime] = None
    duration: Optional[float] = None
    number_of_tests: int = 0
    number_of_normal_values: int = 0
    number_of_low_values: int = 0
    number_of_high_values: int = 0
    number_of_unknown_values: int = 0
    model: ModelStatus = Field(default_factory=ModelStatus)
    input_summary: str = ""

    def finish(self) -> None:
        self.finish_time = datetime.now(timezone.utc)
        self.duration = (self.finish_time - self.start_time).total_seconds()
