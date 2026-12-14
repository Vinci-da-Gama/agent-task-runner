"""Store tasks in Supabase. Without Supabase configured everything is skipped, so the
backend still runs locally.

Keys come from app.config (single source: the .env at the repo root, or env vars injected
from CI secrets).
"""

from supabase import create_client

from app import config

_client = None

# GET /tasks only returns the columns the list page needs; steps is not included here
TASK_COLUMNS = "id,prompt,status,result,input_tokens,output_tokens,created_at"


def get_db():
    global _client
    url, key = config.supabase_url(), config.supabase_secret_key()
    if not url or not key:
        return None
    if _client is None:
        _client = create_client(url, key)
    return _client


def save_task(row: dict) -> None:
    db = get_db()
    if db:
        db.table("tasks").insert(row).execute()


def list_tasks(limit: int = 20, offset: int = 0) -> list[dict]:
    """The list page only needs these columns; steps (a jsonb blob) can be large."""
    db = get_db()
    if not db:
        return []
    res = (
        db.table("tasks")
        .select(TASK_COLUMNS)
        .order("created_at", desc=True)
        .range(offset, offset + limit - 1)  # range is inclusive on both ends
        .execute()
    )
    return res.data


def save_event(task_id: str, seq: int, event: dict) -> None:
    db = get_db()
    if db:
        db.table("task_events").insert({"task_id": task_id, "seq": seq, "event": event}).execute()


def list_events(task_id: str, after_seq: int = 0) -> list[dict]:
    db = get_db()
    if not db:
        return []
    res = (
        db.table("task_events")
        .select("event")
        .eq("task_id", task_id)
        .gt("seq", after_seq)
        .order("seq")
        .execute()
    )
    return [row["event"] for row in res.data]
