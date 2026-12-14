"""Pydantic models for requests, responses and emitted events: explicit, strict typing."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class StartTask(BaseModel):
    """New-task payload received over WS: {"prompt": "..."}"""

    prompt: str = Field(min_length=1, max_length=4000)

    @field_validator("prompt")
    @classmethod
    def not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("prompt must not be empty")
        return v


class ResumeTask(BaseModel):
    """Reconnect payload received over WS: {"task_id": "...", "last_seq": 3}"""

    task_id: str = Field(min_length=1)
    last_seq: int = Field(default=0, ge=0)


class TaskOut(BaseModel):
    """One row returned by GET /tasks"""

    id: str
    prompt: str
    status: Literal["done", "failed"]
    result: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    steps: list[dict] = Field(default_factory=list)
    created_at: str | None = None


class StepEvent(BaseModel):
    type: Literal["step"] = "step"
    step: int
    message: str


class TokensEvent(BaseModel):
    type: Literal["tokens"] = "tokens"
    step: int
    input_tokens: int
    output_tokens: int


class DoneEvent(BaseModel):
    type: Literal["done"] = "done"
    result: str
    input_tokens: int
    output_tokens: int


class ErrorEvent(BaseModel):
    type: Literal["error"] = "error"
    message: str


# Events pushed to the browser (seq is added by runs.Run.emit); a wrong shape fails fast
AgentEvent = StepEvent | TokensEvent | DoneEvent | ErrorEvent
