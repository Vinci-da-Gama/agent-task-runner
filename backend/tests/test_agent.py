import asyncio
from types import SimpleNamespace as NS

import pytest

from app.agent import run_agent


class FakeClaude:
    """假的 Claude：第 1 次要求调用工具，第 2 次给出总结。不花钱、不联网。"""

    def __init__(self, responses):
        self._responses = list(responses)
        self.beta = NS(messages=NS(create=self._create))

    async def _create(self, **kwargs):
        return self._responses.pop(0)


def usage(i, o):
    return NS(input_tokens=i, output_tokens=o)


TOOL_CALL = NS(
    stop_reason="tool_use",
    usage=usage(100, 20),
    content=[NS(type="tool_use", id="tu_1", name="fetch_url", input={"url": "https://example.com"})],
)
FINAL = NS(stop_reason="end_turn", usage=usage(300, 50), content=[NS(type="text", text="总结完成")])


def run(coro):
    return asyncio.run(coro)


def test_tool_loop_sums_tokens_and_emits_steps():
    events = []

    async def emit(e):
        events.append(e)

    async def fake_fetch(url):
        return "Example Domain"

    out = run(run_agent("总结 https://example.com", FakeClaude([TOOL_CALL, FINAL]), emit, fetch=fake_fetch))
    assert out == {"result": "总结完成", "input_tokens": 400, "output_tokens": 70}
    assert any("正在打开 https://example.com" in e.get("message", "") for e in events)


def test_tool_error_is_sent_back_not_crash():
    events = []

    async def emit(e):
        events.append(e)

    async def broken_fetch(url):
        raise ValueError("timeout")

    out = run(run_agent("x", FakeClaude([TOOL_CALL, FINAL]), emit, fetch=broken_fetch))
    assert out["result"] == "总结完成"
    assert any("打开失败" in e.get("message", "") for e in events)


def test_stops_after_max_steps():
    async def emit(e):
        pass

    async def fake_fetch(url):
        return "x"

    with pytest.raises(RuntimeError):
        run(run_agent("x", FakeClaude([TOOL_CALL] * 10), emit, fetch=fake_fetch))
