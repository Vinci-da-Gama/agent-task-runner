"""Optional manual smoke test: makes one real Claude call to verify the key works
(costs a few cents).

Local: fill ANTHROPIC_API_KEY in the .env at the repository root, then
    cd backend && source .venv/bin/activate && python scripts/claude_smoke.py

GitHub Actions: trigger the "Claude live smoke test" workflow manually (it never runs on
push). There the key comes from a repository secret, injected as an env var of the same name.
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make `import app.*` work

import anthropic  # noqa: E402

from app import config  # noqa: E402
from app.agent import run_agent  # noqa: E402


async def main() -> int:
    key = config.anthropic_api_key()
    if not key:
        print(
            "ANTHROPIC_API_KEY is not set: add it to the .env at the repo root locally, or set "
            "the ANTHROPIC_API_KEY repository secret for GitHub Actions",
            file=sys.stderr,
        )
        return 1

    async def emit(event: dict) -> None:
        print(f"[{event['type']}] {event.get('message', '')}".strip())

    out = await run_agent(
        "Reply with the single word: pong",
        anthropic.AsyncAnthropic(api_key=key),
        emit,
    )
    print("result:", out["result"][:200])
    print("tokens:", out["input_tokens"], "in /", out["output_tokens"], "out")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
