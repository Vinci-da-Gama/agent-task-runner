"""所有密钥的唯一入口。

密钥只放在仓库根目录的 .env 文件里（不进 Git，模板见 .env.example）。
任何代码要 key 都必须通过这个模块拿，不要在别的地方直接读环境变量。

GitHub Actions 里没有这个文件：CI 通过 Repository secrets 注入同名环境变量，
load_dotenv(override=False) 不会覆盖进程里已有的变量，所以 CI 和本地用同一套代码。
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# backend/app/config.py -> parents[2] 就是仓库根目录
REPO_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = REPO_ROOT / ".env"

# override=False：进程里已经有的变量（例如 CI secrets）优先，本地则读 .env 文件
load_dotenv(ENV_FILE, override=False)


def get(name: str, default: str = "") -> str:
    """读一个变量（来自根目录 .env，或 CI 注入的同名环境变量）。"""
    return (os.getenv(name) or default).strip()


def anthropic_api_key() -> str:
    """Claude API key。"""
    return get("ANTHROPIC_API_KEY")


def supabase_url() -> str:
    return get("SUPABASE_URL")


def supabase_secret_key() -> str:
    return get("SUPABASE_SECRET_KEY")


def allowed_origins() -> list[str]:
    """允许访问后端的前端来源（逗号分隔），默认只允许本地开发用的 :3000。"""
    raw = get("ALLOWED_ORIGINS", "http://localhost:3000")
    return [o.strip() for o in raw.split(",") if o.strip()]
