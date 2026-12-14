"""Run lifecycle: memory cap, expiry pruning, DB failures do not kill the task."""

import asyncio

import pytest
from pydantic import ValidationError

from app import db, runs


def _fake_agent(result="ok"):
    async def agent(prompt, client, emit):
        await emit({"type": "step", "step": 1, "message": "Fetching https://example.com"})
        return {"result": result, "input_tokens": 1, "output_tokens": 1}

    return agent


def _noop(*args, **kwargs):
    return None


def test_finished_runs_are_capped_in_memory(monkeypatch):
    monkeypatch.setattr(db, "save_event", _noop)
    monkeypatch.setattr(db, "save_task", _noop)
    runs.RUNS.clear()

    async def main():
        for i in range(runs.MAX_RUNS + 10):
            runs.start_run(f"p{i}", None, _fake_agent())
        for _ in range(300):
            await asyncio.sleep(0.01)
            if len(runs.RUNS) <= runs.MAX_RUNS and all(r.finished for r in runs.RUNS.values()):
                break
        return len(runs.RUNS)

    count = asyncio.run(main())
    runs.RUNS.clear()
    assert count <= runs.MAX_RUNS == 50


def test_expired_finished_runs_are_dropped(monkeypatch):
    runs.RUNS.clear()
    run = runs.Run("p")
    run.close()
    runs.RUNS[run.task_id] = run
    monkeypatch.setattr(runs, "RUN_TTL_SECONDS", -1)  # make every finished run look expired
    runs._prune()
    assert run.task_id not in runs.RUNS


def test_prune_never_drops_a_running_task():
    runs.RUNS.clear()
    running = runs.Run("running")
    runs.RUNS[running.task_id] = running
    for i in range(runs.MAX_RUNS):
        done = runs.Run(f"done{i}")
        done.close()
        runs.RUNS[done.task_id] = done
    runs._prune()
    assert running.task_id in runs.RUNS
    assert len(runs.RUNS) == runs.MAX_RUNS
    runs.RUNS.clear()


def test_db_failure_does_not_fail_the_task(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("supabase down")

    monkeypatch.setattr(db, "save_event", boom)
    monkeypatch.setattr(db, "save_task", boom)
    runs.RUNS.clear()

    async def main():
        run = runs.start_run("p", None, _fake_agent())
        for _ in range(300):
            await asyncio.sleep(0.01)
            if run.finished:
                break
        return run

    run = asyncio.run(main())
    runs.RUNS.clear()
    assert run.finished
    assert [e["type"] for e in run.events] == ["step", "done"]
    assert run.events[-1]["result"] == "ok"


def test_emit_validates_event_shape(monkeypatch):
    monkeypatch.setattr(db, "save_event", lambda *a: None)
    run = runs.Run("p")

    asyncio.run(run.emit({"type": "step", "step": 1, "message": "x"}))
    assert run.events == [{"type": "step", "step": 1, "message": "x", "seq": 1}]

    with pytest.raises(ValidationError):
        asyncio.run(run.emit({"type": "nonsense", "foo": 1}))
    with pytest.raises(ValidationError):
        asyncio.run(run.emit({"type": "step", "step": 1}))  # missing message
    assert len(run.events) == 1  # a failed validation does not pollute the recorded events
