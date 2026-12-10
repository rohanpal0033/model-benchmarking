from datetime import datetime
from pydantic import BaseModel, ConfigDict


class DatasetCreate(BaseModel):
    name: str
    total_items: int = 0
    metadata_json: dict | None = None


class DatasetResponse(BaseModel):
    id: int
    name: str
    total_items: int
    metadata_json: dict | None


class AnnotatorCreate(BaseModel):
    name: str
    role: str | None = None
    experience_level: str | None = None


class AnnotatorResponse(BaseModel):
    id: int
    name: str
    role: str | None
    experience_level: str | None


class ModelCreate(BaseModel):
    name: str
    version: str | None = None
    framework: str | None = None
    description: str | None = None


class ModelResponse(BaseModel):
    id: int
    name: str
    version: str | None
    framework: str | None
    description: str | None
    latest_rank: int | None = None
    latest_inference_time: float | None = None
    latest_benchmark_date: datetime | None = None
    checkpoint_size_mb: float | None = None
    has_checkpoint: bool = False


class AnnotationFileResponse(BaseModel):
    id: int
    file_name: str
    source_type: str
    normalized_count: int
    upload_status: str
    annotator_id: int | None = None
    model_id: int | None = None
    created_at: datetime
