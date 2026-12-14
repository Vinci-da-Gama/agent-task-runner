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
        await emit({"type": "step", "step": 1, "message": "正在打开 https://example.com"})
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
    """没填 ANTHROPIC_API_KEY（根目录 .env 和 CI secrets 都没有）时，
    页面应该看到看得懂的提示，而不是连接直接断掉。"""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    with TestClient(main.app).websocket_connect("/ws") as ws:
        ws.send_json({"prompt": "hi"})
        msg = ws.receive_json()
        assert msg["type"] == "error"
        assert "ANTHROPIC_API_KEY" in msg["message"]


def test_invalid_payloads_return_errors(monkeypatch):
    """pydantic 校验：类型不对的入参返回 error 事件，而不是把连接弄崩。"""
    with TestClient(main.app).websocket_connect("/ws") as ws:
        ws.send_json({"prompt": 123})  # prompt 必须是字符串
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
    # /tasks 现在在 OpenAPI 里有响应 schema 了
    schema = main.app.openapi()["paths"]["/tasks"]["get"]["responses"]["200"]["content"][
        "application/json"
    ]["schema"]
    assert schema


def test_reconnect_replays_missed_events(monkeypatch):
    """模拟刷新：第 1 个连接收到 seq 1 后断开；任务继续跑；
    第 2 个连接带 last_seq=1，应该补到 seq 2、3、4，不重复 seq 1。"""

    async def slow_agent(prompt, client, emit):
        await emit({"type": "step", "step": 1, "message": "正在打开第 1 个网站"})
        await asyncio.sleep(0.2)  # 这段时间里页面"刷新"了
        await emit({"type": "step", "step": 2, "message": "正在打开第 2 个网站"})
        await emit({"type": "step", "step": 3, "message": "正在写总结"})
        return {"result": "ok", "input_tokens": 1, "output_tokens": 1}

    setup_fakes(monkeypatch, slow_agent)
    with TestClient(main.app) as client:
        with client.websocket_connect("/ws") as ws:
            ws.send_json({"prompt": "hi"})
            task_id = ws.receive_json()["task_id"]
            assert ws.receive_json()["seq"] == 1
        # 第 1 个连接已关闭（= 用户刷新页面）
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
