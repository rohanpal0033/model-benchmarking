from pydantic import BaseModel, Field

class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    pipeline_type: str = Field(default="mixed", pattern="^(mixed|human_vs_human|model_vs_human|model_vs_model)$")

class ProjectResponse(BaseModel):
    id: int
    name: str
    description: str | None
    pipeline_type: str
    status: str
