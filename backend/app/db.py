"""把任务存进 Supabase。没配置 Supabase 时自动跳过，方便本地先跑通。"""
import os

from supabase import create_client

_client = None


def get_db():
    global _client
    url, key = os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SECRET_KEY")
    if not url or not key:
        return None
    if _client is None:
        _client = create_client(url, key)
    return _client


def save_task(row: dict) -> None:
    db = get_db()
    if db:
        db.table("tasks").insert(row).execute()


def list_tasks(limit: int = 20) -> list[dict]:
    db = get_db()
    if not db:
        return []
    res = db.table("tasks").select("*").order("created_at", desc=True).limit(limit).execute()
    return res.data
