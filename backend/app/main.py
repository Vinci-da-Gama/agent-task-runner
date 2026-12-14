import asyncio
import contextlib
from typing import Annotated

import anthropic
from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError

from app import config, db
from app.agent import run_agent
from app.models import ResumeTask, StartTask, TaskOut
from app.runs import RUNS, start_run

app = FastAPI(title="Agent Task Runner")
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.allowed_origins(),  # 根目录 .env 的 ALLOWED_ORIGINS，默认 http://localhost:3000
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_claude():
    # key 只从 app.config 拿（根目录 .env，CI 里是 secrets 注入的同名环境变量）
    key = config.anthropic_api_key()
    if not key:
        raise RuntimeError(
            "缺少 ANTHROPIC_API_KEY：请在仓库根目录的 .env 里填写（参考 .env.example）"
        )
    return anthropic.AsyncAnthropic(api_key=key)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/tasks", response_model=list[TaskOut])
def tasks(
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return db.list_tasks(limit=limit, offset=offset)


@app.websocket("/ws")
async def ws_task(ws: WebSocket):
    """两种用法：
    新任务：{"prompt": "..."}
    重连补齐：{"task_id": "...", "last_seq": 3} -> 补发 seq > 3 的事件，再继续推新的"""
    await ws.accept()
    try:
        data = await ws.receive_json()
        if not isinstance(data, dict):
            await ws.send_json({"type": "error", "message": "参数不合法：需要 JSON 对象"})
            return
        try:
            if data.get("task_id"):
                req: ResumeTask | StartTask = ResumeTask.model_validate(data)
            else:
                req = StartTask.model_validate(data)
        except ValidationError as exc:
            await ws.send_json(
                {"type": "error", "message": f"参数不合法：{exc.errors()[0]['msg']}"}
            )
            return

        if isinstance(req, ResumeTask):
            last_seq = req.last_seq
            run = RUNS.get(req.task_id)
            if run is None:
                # 服务器重启过（或内存里的任务已过期清理）：从 Supabase 补发
                events = await asyncio.to_thread(db.list_events, req.task_id, last_seq)
                for e in events:
                    await ws.send_json(e)
                if not events:
                    await ws.send_json({"type": "error", "message": "找不到这个任务"})
                return
        else:
            last_seq = 0
            try:
                client = get_claude()
            except RuntimeError as exc:
                # 没有 key 时给页面一个看得懂的错误，而不是直接断开连接
                await ws.send_json({"type": "error", "message": str(exc)})
                return
            run = start_run(req.prompt, client, run_agent)
            await ws.send_json({"type": "started", "task_id": run.task_id})
        # 先记下任务是否已结束，再订阅（中间没有 await，不会漏事件）
        already_finished = run.finished
        queue: asyncio.Queue = asyncio.Queue()
        if not already_finished:
            run.listeners.add(queue)
        try:
            # 1) 补发错过的事件
            for e in list(run.events):
                if e["seq"] > last_seq:
                    await ws.send_json(e)
                    last_seq = e["seq"]
            # 2) 继续实时推送，直到任务结束
            if not already_finished:
                while (e := await queue.get()) is not None:
                    if e["seq"] > last_seq:  # 去重：补发过的不再发
                        await ws.send_json(e)
                        last_seq = e["seq"]
        finally:
            run.listeners.discard(queue)
    except WebSocketDisconnect:
        pass  # 页面关了或刷新了：任务在后台继续跑，重连时补齐
    finally:
        with contextlib.suppress(RuntimeError):
            await ws.close()
