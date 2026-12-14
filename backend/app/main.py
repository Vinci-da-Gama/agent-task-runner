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
    allow_origins=config.allowed_origins(),  # ALLOWED_ORIGINS from the root .env, default :3000
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_claude():
    # the key comes only from app.config (root .env, or env vars injected by CI secrets)
    key = config.anthropic_api_key()
    if not key:
        raise RuntimeError(
            "Missing ANTHROPIC_API_KEY: add it to the .env file at the repository root "
            "(see .env.example)"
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
    """Two modes:
    new task:  {"prompt": "..."}
    reconnect: {"task_id": "...", "last_seq": 3} -> replay events with seq > 3, then keep streaming"""
    await ws.accept()
    try:
        data = await ws.receive_json()
        if not isinstance(data, dict):
            await ws.send_json(
                {"type": "error", "message": "Invalid payload: expected a JSON object"}
            )
            return
        try:
            if data.get("task_id"):
                req: ResumeTask | StartTask = ResumeTask.model_validate(data)
            else:
                req = StartTask.model_validate(data)
        except ValidationError as exc:
            await ws.send_json(
                {"type": "error", "message": f"Invalid payload: {exc.errors()[0]['msg']}"}
            )
            return

        if isinstance(req, ResumeTask):
            last_seq = req.last_seq
            run = RUNS.get(req.task_id)
            if run is None:
                # server restarted (or the run was pruned from memory): replay from Supabase
                events = await asyncio.to_thread(db.list_events, req.task_id, last_seq)
                for e in events:
                    await ws.send_json(e)
                if not events:
                    await ws.send_json({"type": "error", "message": "Task not found"})
                return
        else:
            last_seq = 0
            try:
                client = get_claude()
            except RuntimeError as exc:
                # no key: give the page a readable error instead of dropping the connection
                await ws.send_json({"type": "error", "message": str(exc)})
                return
            run = start_run(req.prompt, client, run_agent)
            await ws.send_json({"type": "started", "task_id": run.task_id})
        # note whether the task already finished, then subscribe (no await in between,
        # so no event can be missed)
        already_finished = run.finished
        queue: asyncio.Queue = asyncio.Queue()
        if not already_finished:
            run.listeners.add(queue)
        try:
            # 1) replay the events that were missed
            for e in list(run.events):
                if e["seq"] > last_seq:
                    await ws.send_json(e)
                    last_seq = e["seq"]
            # 2) keep streaming live until the task finishes
            if not already_finished:
                while (e := await queue.get()) is not None:
                    if e["seq"] > last_seq:  # dedupe: never send an event twice
                        await ws.send_json(e)
                        last_seq = e["seq"]
        finally:
            run.listeners.discard(queue)
    except WebSocketDisconnect:
        pass  # page closed or refreshed: the task keeps running in the background
    finally:
        with contextlib.suppress(RuntimeError):
            await ws.close()
