"""db.py query construction: list selects only list columns and paginates (fake client, offline)."""

from types import SimpleNamespace as NS

from app import config, db


class FakeQuery:
    def __init__(self, log, data):
        self.log = log
        self._data = data

    def select(self, cols):
        self.log.append(("select", cols))
        return self

    def order(self, col, desc=False):
        self.log.append(("order", col, desc))
        return self

    def range(self, start, end):
        self.log.append(("range", start, end))
        return self

    def eq(self, col, val):
        self.log.append(("eq", col, val))
        return self

    def gt(self, col, val):
        self.log.append(("gt", col, val))
        return self

    def insert(self, row):
        self.log.append(("insert", row))
        return self

    def execute(self):
        return NS(data=self._data)


class FakeDB:
    def __init__(self, data):
        self.log: list[tuple] = []
        self.data = data

    def table(self, name):
        self.log.append(("table", name))
        return FakeQuery(self.log, self.data)


def test_list_tasks_selects_list_columns_and_paginates(monkeypatch):
    fake = FakeDB([{"id": "1"}])
    monkeypatch.setattr(db, "get_db", lambda: fake)

    rows = db.list_tasks(limit=5, offset=10)

    assert rows == [{"id": "1"}]
    assert ("table", "tasks") in fake.log
    assert ("select", db.TASK_COLUMNS) in fake.log
    assert "steps" not in db.TASK_COLUMNS
    assert ("order", "created_at", True) in fake.log
    assert ("range", 10, 14) in fake.log


def test_list_events_filters_after_seq(monkeypatch):
    fake = FakeDB([{"event": {"seq": 2, "type": "step"}}])
    monkeypatch.setattr(db, "get_db", lambda: fake)

    events = db.list_events("task-1", after_seq=1)

    assert events == [{"seq": 2, "type": "step"}]
    assert ("table", "task_events") in fake.log
    assert ("eq", "task_id", "task-1") in fake.log
    assert ("gt", "seq", 1) in fake.log
    assert ("order", "seq", False) in fake.log


def test_save_event_inserts_row(monkeypatch):
    fake = FakeDB([])
    monkeypatch.setattr(db, "get_db", lambda: fake)

    db.save_event("task-1", 3, {"type": "step"})

    assert ("insert", {"task_id": "task-1", "seq": 3, "event": {"type": "step"}}) in fake.log


def test_without_supabase_everything_is_a_noop(monkeypatch):
    monkeypatch.setattr(config, "supabase_url", lambda: "")
    monkeypatch.setattr(config, "supabase_secret_key", lambda: "")

    assert db.get_db() is None
    assert db.list_tasks() == []
    assert db.list_events("x") == []
    db.save_task({"id": "1"})  # must not raise
    db.save_event("x", 1, {})


def test_get_db_uses_key_from_config(monkeypatch):
    fake_db = FakeDB([])
    calls = {}

    def fake_create_client(url, key):
        calls["url"], calls["key"] = url, key
        return fake_db

    monkeypatch.setattr(db, "_client", None)
    monkeypatch.setattr(config, "supabase_url", lambda: "https://x.supabase.co")
    monkeypatch.setattr(config, "supabase_secret_key", lambda: "sb_secret_x")
    monkeypatch.setattr(db, "create_client", fake_create_client)

    assert db.get_db() is fake_db
    assert calls == {"url": "https://x.supabase.co", "key": "sb_secret_x"}
    monkeypatch.setattr(db, "_client", None)
