"""任务和 WebSocket 分开：任务在后台跑，页面断开也不停。
每条事件带序号 seq，存内存 + Supabase，重连时按 last_seq 补发。"""
import asyncio
import uuid

from app import db


class Run:
    def __init__(self, prompt: str):
        self.task_id = str(uuid.uuid4())
        self.prompt = prompt
        self.events: list[dict] = []  # 已发生的全部事件，按 seq 排好
        self.finished = False
        self.listeners: set[asyncio.Queue] = set()  # 正在看这个任务的页面

    async def emit(self, event: dict) -> None:
        event = {**event, "seq": len(self.events) + 1}
        self.events.append(event)
        await asyncio.to_thread(db.save_event, self.task_id, event["seq"], event)
        for q in self.listeners:
            q.put_nowait(event)

    def close(self) -> None:
        self.finished = True
        for q in self.listeners:
            q.put_nowait(None)  # None = 任务结束，不会再有新事件


RUNS: dict[str, Run] = {}  # 正在运行或刚跑完的任务（服务器重启后清空）


def start_run(prompt: str, client, agent) -> Run:
    run = Run(prompt)
    RUNS[run.task_id] = run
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
