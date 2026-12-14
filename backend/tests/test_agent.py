import asyncio
from types import SimpleNamespace as NS

import pytest

from app.agent import run_agent


class FakeClaude:
    """Fake Claude: first asks for a tool call, then returns a summary. No cost, no network."""

    def __init__(self, responses):
        self._responses = list(responses)
        self.calls: list[dict] = []
        self.beta = NS(messages=NS(create=self._create))

    async def _create(self, **kwargs):
        self.calls.append(kwargs)
        return self._responses.pop(0)


def usage(i, o):
    return NS(input_tokens=i, output_tokens=o)


TOOL_CALL = NS(
    stop_reason="tool_use",
    usage=usage(100, 20),
    content=[
        NS(type="tool_use", id="tu_1", name="fetch_url", input={"url": "https://example.com"})
    ],
)
FINAL = NS(
    stop_reason="end_turn", usage=usage(300, 50), content=[NS(type="text", text="Summary done")]
)


def run(coro):
    return asyncio.run(coro)


def test_tool_loop_sums_tokens_and_emits_steps():
    events = []

    async def emit(e):
        events.append(e)

    async def fake_fetch(url):
        return "Example Domain"

    out = run(
        run_agent(
            "Summarise https://example.com", FakeClaude([TOOL_CALL, FINAL]), emit, fetch=fake_fetch
        )
    )
    assert out == {"result": "Summary done", "input_tokens": 400, "output_tokens": 70}
    assert any("Fetching https://example.com" in e.get("message", "") for e in events)


def test_tool_error_is_sent_back_not_crash():
    events = []

    async def emit(e):
        events.append(e)

    async def broken_fetch(url):
        raise ValueError("timeout")

    out = run(run_agent("x", FakeClaude([TOOL_CALL, FINAL]), emit, fetch=broken_fetch))
    assert out["result"] == "Summary done"
    assert any("Fetch failed" in e.get("message", "") for e in events)


def test_stops_after_max_steps():
    async def emit(e):
        pass

    async def fake_fetch(url):
        return "x"

    with pytest.raises(RuntimeError):
        run(run_agent("x", FakeClaude([TOOL_CALL] * 10), emit, fetch=fake_fetch))


def test_same_url_is_fetched_only_once():
    """The model asks for the same URL twice; it is fetched only once (saves HTTP and tokens)."""
    events = []

    async def emit(e):
        events.append(e)

    fetches = []

    async def fake_fetch(url):
        fetches.append(url)
        return "Example Domain"

    tool_call_2 = NS(
        stop_reason="tool_use",
        usage=usage(50, 10),
        content=[
            NS(type="tool_use", id="tu_2", name="fetch_url", input={"url": "https://example.com"})
        ],
    )
    out = run(run_agent("x", FakeClaude([TOOL_CALL, tool_call_2, FINAL]), emit, fetch=fake_fetch))
    assert fetches == ["https://example.com"]
    assert out["result"] == "Summary done"
    assert any("Reusing cached fetch" in e.get("message", "") for e in events)


def test_max_tokens_stop_reason_raises_instead_of_returning_half_answer():
    truncated = NS(
        stop_reason="max_tokens", usage=usage(1, 1500), content=[NS(type="text", text="truncated")]
    )

    async def emit(e):
        pass

    with pytest.raises(RuntimeError, match="max_tokens"):
        run(run_agent("x", FakeClaude([truncated]), emit))


def test_request_uses_small_output_budget():
    fake = FakeClaude([FINAL])

    async def emit(e):
        pass

    run(run_agent("x", fake, emit))
    assert fake.calls[0]["max_tokens"] == 1500


def test_tool_description_matches_max_chars():
    """The character count in the tool description must match what fetch_url actually truncates."""
    from app.agent import TOOLS
    from app.tools import MAX_CHARS

    assert MAX_CHARS == 2500
    assert str(MAX_CHARS) in TOOLS[0]["description"]


def test_system_prompt_has_no_length_limit_sentence():
    from app.agent import SYSTEM

    assert "150 words" not in SYSTEM
