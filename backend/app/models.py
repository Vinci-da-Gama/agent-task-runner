"""请求 / 响应的 pydantic 模型：显式、严格的类型校验。"""

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class StartTask(BaseModel):
    """WS 收到的新任务消息：{"prompt": "..."}"""

    prompt: str = Field(min_length=1, max_length=4000)

    @field_validator("prompt")
    @classmethod
    def not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("prompt 不能为空")
        return v


class ResumeTask(BaseModel):
    """WS 收到的重连消息：{"task_id": "...", "last_seq": 3}"""

    task_id: str = Field(min_length=1)
    last_seq: int = Field(default=0, ge=0)


class TaskOut(BaseModel):
    """GET /tasks 返回的每一行"""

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


# 后端推给前端的事件（seq 由 runs.Run.emit 加上）；形状写错会立刻报错
AgentEvent = StepEvent | TokensEvent | DoneEvent | ErrorEvent
