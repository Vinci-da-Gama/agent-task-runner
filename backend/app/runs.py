"""任务和 WebSocket 分开：任务在后台跑，页面断开也不停。
每条事件带序号 seq，存内存 + Supabase，重连时按 last_seq 补发。"""

import asyncio
import logging
import time
import uuid

from pydantic import TypeAdapter

from app import db
from app.models import AgentEvent

logger = logging.getLogger(__name__)

_EVENT_ADAPTER: TypeAdapter[AgentEvent] = TypeAdapter(AgentEvent)

MAX_RUNS = 50  # 内存里最多保留多少个任务（run）
RUN_TTL_SECONDS = 600  # 已结束的任务在内存里留多久；之后从内存清掉，重连时从数据库补发


class Run:
    def __init__(self, prompt: str):
        self.task_id = str(uuid.uuid4())
        self.prompt = prompt
        self.events: list[dict] = []  # 已发生的全部事件，按 seq 排好
        self.finished = False
        self.finished_at: float | None = None
        self.listeners: set[asyncio.Queue] = set()  # 正在看这个任务的页面

    async def emit(self, event: dict) -> None:
        # pydantic 校验事件形状：写错了在这里就抛错，而不是把坏数据推给前端
        validated = _EVENT_ADAPTER.validate_python(event).model_dump()
        event = {**validated, "seq": len(self.events) + 1}
        self.events.append(event)
        try:
            await asyncio.to_thread(db.save_event, self.task_id, event["seq"], event)
        except Exception:  # 落库失败（例如 Supabase 挂了）不能让整个任务失败
            logger.exception("save_event failed: task=%s seq=%s", self.task_id, event["seq"])
        for q in self.listeners:
            q.put_nowait(event)

    def close(self) -> None:
        self.finished = True
        self.finished_at = time.monotonic()
        for q in self.listeners:
            q.put_nowait(None)  # None = 任务结束，不会再有新事件


RUNS: dict[str, Run] = {}  # 正在运行或刚跑完的任务（服务器重启后清空）


def _prune() -> None:
    """清掉过期的已完成任务；数量超上限时从最旧的开始丢（正在跑的不动）。"""
    now = time.monotonic()
    for task_id, run in list(RUNS.items()):
        if run.finished and run.finished_at is not None and now - run.finished_at > RUN_TTL_SECONDS:
            RUNS.pop(task_id, None)
    if len(RUNS) <= MAX_RUNS:
        return
    # dict 按插入顺序遍历，最旧的在前面
    for task_id in list(RUNS):
        if len(RUNS) <= MAX_RUNS:
            break
        if RUNS[task_id].finished:
            RUNS.pop(task_id, None)


def start_run(prompt: str, client, agent) -> Run:
    run = Run(prompt)
    RUNS[run.task_id] = run
    _prune()
    asyncio.create_task(_execute(run, client, agent))
    return run


async def _execute(run: Run, client, agent) -> None:
    try:
        out = await agent(run.prompt, client, run.emit)
        status = "done"
        await run.emit({"type": "done", **out})
    except Exception as exc:
        out = {"result": str(exc), "input_tokens": 0, "output_tokens": 0}
        status = "failed"
        await run.emit({"type": "error", "message": str(exc)})
    run.close()
    _prune()
    try:
        await asyncio.to_thread(
            db.save_task,
            {
                "id": run.task_id,
                "prompt": run.prompt,
                "status": status,
                "steps": run.events,
                **out,
            },
        )
    except Exception:  # 存任务失败也不让异常从后台任务里漏出去
        logger.exception("save_task failed: task=%s", run.task_id)
