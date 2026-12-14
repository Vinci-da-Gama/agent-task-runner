"""可选的手动冒烟测试：真的调用一次 Claude，验证 key 能用（会花几美分）。

本地：先在仓库根目录的 .env 里填好 ANTHROPIC_API_KEY，然后
    cd backend && source .venv/bin/activate && python scripts/claude_smoke.py

GitHub Actions：手动触发 "Claude live smoke test" workflow（不会随 push 自动跑），
那里 key 来自 Repository secret，由 workflow 以同名环境变量注入。
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # 让 import app.* 能用

import anthropic  # noqa: E402

from app import config  # noqa: E402
from app.agent import run_agent  # noqa: E402


async def main() -> int:
    key = config.anthropic_api_key()
    if not key:
        print(
            "ANTHROPIC_API_KEY 没设置：本地请填仓库根目录的 .env；"
            "GitHub Actions 请设置 Repository secret ANTHROPIC_API_KEY",
            file=sys.stderr,
        )
        return 1

    async def emit(event: dict) -> None:
        print(f"[{event['type']}] {event.get('message', '')}".strip())

    out = await run_agent(
        "请只回复一个词：pong",
        anthropic.AsyncAnthropic(api_key=key),
        emit,
    )
    print("result:", out["result"][:200])
    print("tokens:", out["input_tokens"], "in /", out["output_tokens"], "out")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
