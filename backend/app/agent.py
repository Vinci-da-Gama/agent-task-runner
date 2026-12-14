"""Minimal LLM tool-use loop."""

from collections.abc import Awaitable, Callable

from app.tools import MAX_CHARS, fetch_url

MODEL = "claude-opus-5-5"
MAX_STEPS = 6  # at most 6 round trips with the model: prevents loops and caps the cost

TOOLS = [
    {
        "name": "fetch_url",
        "description": f"Download a web page and return its visible text (first {MAX_CHARS} characters).",
        "input_schema": {
            "type": "object",
            "properties": {"url": {"type": "string", "description": "Full http(s) URL"}},
            "required": ["url"],
            "additionalProperties": False,
        },
        "strict": True,
    }
]

SYSTEM = (
    "You are a research helper. Use fetch_url to read each URL the user gives, "
    "one at a time, then write a short summary in the user's language."
)

Emit = Callable[[dict], Awaitable[None]]


async def run_agent(prompt: str, client, emit: Emit, fetch=fetch_url) -> dict:
    """Run the whole task. Every step calls emit(event), which pushes it to the WebSocket."""
    messages: list[dict] = [{"role": "user", "content": prompt}]
    fetched: dict[str, str] = {}  # fetch each URL only once per task (saves HTTP and tokens)
    total_in = total_out = 0
    for step in range(1, MAX_STEPS + 1):
        await emit(
            {
                "type": "step",
                "step": step,
                "message": f"Round {step}: asking Claude for the next step",
            }
        )
        response = await client.beta.messages.create(
            model=MODEL,
            max_tokens=1500,  # a summary does not need 4000; output tokens are the expensive ones
            system=SYSTEM,
            tools=TOOLS,
            messages=messages,
            output_config={"effort": "low"},  # low effort for practice: saves tokens
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",  # if the model refuses, the server retries with a fallback model
        )
        # Record token usage for this step (cost transparency)
        total_in += response.usage.input_tokens
        total_out += response.usage.output_tokens
        await emit(
            {
                "type": "tokens",
                "step": step,
                "input_tokens": response.usage.input_tokens,
                "output_tokens": response.usage.output_tokens,
            }
        )
        if response.stop_reason == "refusal":
            raise RuntimeError("Claude refused this request")
        if response.stop_reason == "max_tokens":
            # never silently return a half-finished answer
            raise RuntimeError("Answer was truncated at the max_tokens limit, stopping")
        if response.stop_reason != "tool_use":
            # end_turn: the task is done, collect the text
            text = "".join(b.text for b in response.content if b.type == "text")
            return {"result": text, "input_tokens": total_in, "output_tokens": total_out}
        # The model wants to call a tool: run it and send the result back
        messages.append({"role": "assistant", "content": response.content})
        tool_results: list[dict] = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            url = block.input.get("url", "")
            if url in fetched:
                await emit(
                    {"type": "step", "step": step, "message": f"Reusing cached fetch for {url}"}
                )
                tool_results.append(
                    {"type": "tool_result", "tool_use_id": block.id, "content": fetched[url]}
                )
                continue
            await emit({"type": "step", "step": step, "message": f"Fetching {url}"})
            try:
                content = await fetch(url)
                fetched[url] = content
                tool_results.append(
                    {"type": "tool_result", "tool_use_id": block.id, "content": content}
                )
            except Exception as exc:  # a failing tool must not crash the task; tell the model
                await emit({"type": "step", "step": step, "message": f"Fetch failed: {exc}"})
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": f"Error: {exc}",
                        "is_error": True,
                    }
                )
        messages.append({"role": "user", "content": tool_results})
    raise RuntimeError(f"Still not finished after {MAX_STEPS} steps, stopping")
