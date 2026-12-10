from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field

Pipeline = Literal["human_vs_human", "model_vs_human", "model_vs_model"]

class TaskParticipantIn(BaseModel):
    participant_type: Literal["human", "model"]
    participant_id: int
    display_name: str

class TaskCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    pipeline_type: Pipeline
    dataset_id: int | None = None
    iou_threshold: float = Field(default=0.5, ge=0, le=1)
    participants: list[TaskParticipantIn] = Field(min_length=2)

class TaskResponse(BaseModel):
    id: int
    project_id: int
    name: str
    pipeline_type: str
    dataset_id: int | None
    iou_threshold: float
    status: str
    config_json: dict | None
    summary_json: dict | None
    error_message: str | None
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    participants: list[TaskParticipantIn] = []

class BatchRunResponse(BaseModel):
    created: list[TaskResponse]
    failed: list[dict]
