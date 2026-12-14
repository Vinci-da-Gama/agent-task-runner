import asyncio

from fastapi.testclient import TestClient

from app import db, main


def setup_fakes(monkeypatch, agent):
    monkeypatch.setattr(main, "run_agent", agent)
    monkeypatch.setattr(main, "get_claude", lambda: None)
    monkeypatch.setattr(db, "save_task", lambda row: None)
    monkeypatch.setattr(db, "save_event", lambda task_id, seq, event: None)


def test_websocket_streams_progress(monkeypatch):
    async def fake_agent(prompt, client, emit):
        await emit({"type": "step", "step": 1, "message": "Fetching https://example.com"})
        return {"result": "ok", "input_tokens": 10, "output_tokens": 5}

    setup_fakes(monkeypatch, fake_agent)
    with TestClient(main.app) as client, client.websocket_connect("/ws") as ws:
        ws.send_json({"prompt": "hi"})
        assert ws.receive_json()["type"] == "started"
        step = ws.receive_json()
        assert step["type"] == "step" and step["seq"] == 1
        done = ws.receive_json()
        assert done["type"] == "done" and done["seq"] == 2 and done["input_tokens"] == 10


def test_empty_prompt_returns_error():
    with TestClient(main.app).websocket_connect("/ws") as ws:
        ws.send_json({"prompt": "  "})
        assert ws.receive_json()["type"] == "error"


def test_missing_api_key_returns_clear_error(monkeypatch):
    """Without ANTHROPIC_API_KEY (neither the root .env nor CI secrets set it)
    the page gets a readable error instead of a dropped connection."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    with TestClient(main.app).websocket_connect("/ws") as ws:
        ws.send_json({"prompt": "hi"})
        msg = ws.receive_json()
        assert msg["type"] == "error"
        assert "ANTHROPIC_API_KEY" in msg["message"]


def test_invalid_payloads_return_errors(monkeypatch):
    """pydantic validation: malformed payloads get an error event instead of crashing the socket."""
    with TestClient(main.app).websocket_connect("/ws") as ws:
        ws.send_json({"prompt": 123})  # prompt must be a string
        assert ws.receive_json()["type"] == "error"
    with TestClient(main.app).websocket_connect("/ws") as ws:
        ws.send_json({"task_id": "abc", "last_seq": "not-a-number"})
        assert ws.receive_json()["type"] == "error"
    with TestClient(main.app).websocket_connect("/ws") as ws:
        ws.send_json(["not", "an", "object"])
        assert ws.receive_json()["type"] == "error"


def test_tasks_endpoint_validates_rows(monkeypatch):
    row = {
        "id": "1",
        "prompt": "hi",
        "status": "done",
        "result": "ok",
        "input_tokens": 3,
        "output_tokens": 4,
        "steps": [],
        "created_at": "2026-01-01T00:00:00Z",
    }
    monkeypatch.setattr(main.db, "list_tasks", lambda limit=20, offset=0: [row])
    with TestClient(main.app) as client:
        r = client.get("/tasks")
    assert r.status_code == 200
    assert r.json()[0]["id"] == "1"
    # /tasks now has a response schema in OpenAPI
    schema = main.app.openapi()["paths"]["/tasks"]["get"]["responses"]["200"]["content"][
        "application/json"
    ]["schema"]
    assert schema


def test_reconnect_replays_missed_events(monkeypatch):
    """Simulates a refresh: the first socket reads seq 1 then closes; the task keeps
    running; the second socket sends last_seq=1 and gets seq 2, 3, 4 - no duplicate 1."""

    async def slow_agent(prompt, client, emit):
        await emit({"type": "step", "step": 1, "message": "Fetching page 1"})
        await asyncio.sleep(0.2)  # the page is "refreshed" during this time
        await emit({"type": "step", "step": 2, "message": "Fetching page 2"})
        await emit({"type": "step", "step": 3, "message": "Writing the summary"})
        return {"result": "ok", "input_tokens": 1, "output_tokens": 1}

    setup_fakes(monkeypatch, slow_agent)
    with TestClient(main.app) as client:
        with client.websocket_connect("/ws") as ws:
            ws.send_json({"prompt": "hi"})
            task_id = ws.receive_json()["task_id"]
            assert ws.receive_json()["seq"] == 1
        # the first connection is closed now (= the user refreshed the page)
        with client.websocket_connect("/ws") as ws:
            ws.send_json({"task_id": task_id, "last_seq": 1})
            seqs = [ws.receive_json()["seq"] for _ in range(3)]
            assert seqs == [2, 3, 4]


def test_reconnect_after_server_restart_reads_database(monkeypatch):
    monkeypatch.setattr(
        db,
        "list_events",
        lambda task_id, after: [
            {"type": "step", "step": 1, "message": "x", "seq": 2},
            {"type": "done", "result": "ok", "input_tokens": 1, "output_tokens": 1, "seq": 3},
        ],
    )
    with TestClient(main.app).websocket_connect("/ws") as ws:
        ws.send_json({"task_id": "not-in-memory", "last_seq": 1})
        assert ws.receive_json()["seq"] == 2
        assert ws.receive_json()["type"] == "done"


def test_tasks_query_params_are_validated(monkeypatch):
    monkeypatch.setattr(main.db, "list_tasks", lambda limit=20, offset=0: [])
    with TestClient(main.app) as client:
        assert client.get("/tasks?limit=0").status_code == 422
        assert client.get("/tasks?limit=500").status_code == 422
        assert client.get("/tasks?limit=5&offset=1").status_code == 200
