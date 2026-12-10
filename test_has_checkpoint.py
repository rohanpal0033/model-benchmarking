from pydantic import BaseModel, ConfigDict
class ModelRegistry:
    def __init__(self):
        self.id = 1
        self.name = "test"
    @property
    def has_checkpoint(self) -> bool:
        return True

class ModelResponse(BaseModel):
    id: int
    name: str
    has_checkpoint: bool = False
    model_config = ConfigDict(from_attributes=True)

mr = ModelRegistry()
res = ModelResponse.model_validate(mr)
print(res.model_dump())
