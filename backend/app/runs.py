"""Runs are decoupled from WebSockets: a task keeps running in the background even when
the page disconnects. Every event carries a sequence number (seq), is kept in memory and
saved to Supabase, so a reconnect can replay only what was missed (by last_seq)."""

import asyncio
import logging
import time
import uuid

from pydantic import TypeAdapter

from app import db
from app.models import AgentEvent

logger = logging.getLogger(__name__)

_EVENT_ADAPTER: TypeAdapter[AgentEvent] = TypeAdapter(AgentEvent)

MAX_RUNS = 50  # how many runs to keep in memory at most
RUN_TTL_SECONDS = (
    600  # how long a finished run stays in memory; afterwards replay comes from the DB
)


class Run:
    def __init__(self, prompt: str):
        self.task_id = str(uuid.uuid4())
        self.prompt = prompt
        self.events: list[dict] = []  # every event so far, in seq order
        self.finished = False
        self.finished_at: float | None = None
        self.listeners: set[asyncio.Queue] = set()  # pages currently watching this task

    async def emit(self, event: dict) -> None:
        # validate the event shape with pydantic: a bad shape fails here instead of
        # being pushed to the browser
        validated = _EVENT_ADAPTER.validate_python(event).model_dump()
        event = {**validated, "seq": len(self.events) + 1}
        self.events.append(event)
        try:
            await asyncio.to_thread(db.save_event, self.task_id, event["seq"], event)
        except Exception:  # a DB failure (e.g. Supabase down) must not fail the whole task
            logger.exception("save_event failed: task=%s seq=%s", self.task_id, event["seq"])
        for q in self.listeners:
            q.put_nowait(event)

    def close(self) -> None:
        self.finished = True
        self.finished_at = time.monotonic()
        for q in self.listeners:
            q.put_nowait(None)  # None = the task is over, no more events


RUNS: dict[str, Run] = {}  # running or recently finished tasks (empty after a server restart)


def _prune() -> None:
    """Drop expired finished runs; when over the cap, drop the oldest finished ones
    (never touch a running task)."""
    now = time.monotonic()
    for task_id, run in list(RUNS.items()):
        if run.finished and run.finished_at is not None and now - run.finished_at > RUN_TTL_SECONDS:
            RUNS.pop(task_id, None)
    if len(RUNS) <= MAX_RUNS:
        return
    # dict iteration follows insertion order, oldest first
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
    except Exception:  # never let a save failure escape the background task
        logger.exception("save_task failed: task=%s", run.task_id)
