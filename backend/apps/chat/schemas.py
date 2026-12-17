from typing import Literal

from pydantic import BaseModel, Field


class AgentAnswer(BaseModel):
    answer: str
    answerable: bool
    confidence: float = Field(ge=0.0, le=1.0)
    language: Literal["bn", "en", "banglish"]
    source_chunk_ids: list[int] = Field(default_factory=list)
