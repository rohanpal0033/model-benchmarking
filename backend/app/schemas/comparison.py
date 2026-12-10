from pydantic import BaseModel, Field


class HumanComparisonRequest(BaseModel):
    annotation_file_ids: list[int] = Field(min_length=2)
    iou_threshold: float = Field(default=0.5, ge=0, le=1)


class ModelBenchmarkRequest(BaseModel):
    model_annotation_file_id: int
    human_annotation_file_ids: list[int] = Field(min_length=1)
    iou_threshold: float = Field(default=0.5, ge=0, le=1)


class ComparisonResponse(BaseModel):
    id: int
    comparison_type: str
    status: str
    summary_json: dict | None = None
    error_message: str | None = None
