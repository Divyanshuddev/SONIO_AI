from typing import Any

from pydantic import BaseModel, Field


class AnalysisStartRequest(BaseModel):
    audio_id: str = Field(..., min_length=1)


class StemSeparationRequest(BaseModel):
    model_name: str = Field(default="htdemucs", pattern="^(htdemucs|htdemucs_6s)$")


class StageDetailSchema(BaseModel):
    stage: str
    label: str
    status: str
    message: str
    started_at: str | None = None
    completed_at: str | None = None


class AnalysisStatusResponse(BaseModel):
    analysis_id: str
    status: str
    current_stage: str
    progress: int
    stage_details: list[StageDetailSchema]
    error_message: str | None = None
    updated_at: str
    completed_at: str | None = None


class AnalysisJobResponse(BaseModel):
    analysis_id: str
    audio_id: str
    filename: str
    duration_seconds: float
    file_size_bytes: int
    stream_url: str
    status: str
    current_stage: str
    progress: int
    stage_details: list[StageDetailSchema]
    error_message: str | None = None
    created_at: str
    updated_at: str
    completed_at: str | None = None
    report: dict[str, Any] | None = None
    stem_state: dict[str, Any] | None = None
