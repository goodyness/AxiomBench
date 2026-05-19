from pydantic import BaseModel, Field, field_validator
from typing import Any, Literal


class GoldenResponse(BaseModel):
    answer: str | int | float
    reasoning: list[str] = Field(min_length=1, max_length=50)

    @field_validator("reasoning")
    @classmethod
    def reasoning_items_non_empty(cls, v: list[str]) -> list[str]:
        for item in v:
            if not item.strip():
                raise ValueError("reasoning items must be non-empty")
        return v


class Verification(BaseModel):
    method: str = Field(min_length=1)
    metadata: dict[str, Any] | None = None


class Task(BaseModel):
    id: str = Field(min_length=1)
    category: Literal[
        "logic",
        "math",
        "coding",
        "constraint",
        "graph",
        "chemistry",
        "polymorph",
        "computer_science",
        "engineering",
    ]
    difficulty: int = Field(ge=1, le=100)
    prompt: str = Field(min_length=1, max_length=12000)
    reference_code: str | None = None
    language: str = "python"
    assets: dict[str, str] | None = None
    golden_response: GoldenResponse
    verification: Verification

    model_config = {"frozen": True}  # immutable after construction
