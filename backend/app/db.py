"""把任务存进 Supabase。没配置 Supabase 时自动跳过，方便本地先跑通。

密钥从 app.config 拿（唯一来源：仓库根目录的 .env，CI 里是 secrets 注入的环境变量）。
"""

from supabase import create_client

from app import config

_client = None

# GET /tasks 只返回列表页要用的列；steps 不在这里（详情时才需要）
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
    """列表页只需要这几个字段，不带 steps（那份 jsonb 可能很大）。"""
    db = get_db()
    if not db:
        return []
    res = (
        db.table("tasks")
        .select(TASK_COLUMNS)
        .order("created_at", desc=True)
        .range(offset, offset + limit - 1)  # range 两端都包含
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
