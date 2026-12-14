"""最小的 LLM 工具调用循环（tool-use loop）。"""

from collections.abc import Awaitable, Callable

from app.tools import fetch_url

MODEL = "claude-opus-5-5"
MAX_STEPS = 6  # 最多和模型来回 6 轮，防止死循环、控制花费

TOOLS = [
    {
        "name": "fetch_url",
        "description": "Download a web page and return its visible text (first 4000 characters).",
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
    "one at a time, then write a short summary in the user's language. "
    "Keep the final answer under about 150 words unless the user asks for more."
)

Emit = Callable[[dict], Awaitable[None]]


async def run_agent(prompt: str, client, emit: Emit, fetch=fetch_url) -> dict:
    """跑完整个任务。每一步都调用 emit(event)，由调用方推给 WebSocket。"""
    messages: list[dict] = [{"role": "user", "content": prompt}]
    fetched: dict[str, str] = {}  # 同一任务里同一个 URL 只抓一次（省 HTTP 也省 token）
    total_in = total_out = 0
    for step in range(1, MAX_STEPS + 1):
        await emit({"type": "step", "step": step, "message": f"第 {step} 轮：请 Claude 思考下一步"})
        response = await client.beta.messages.create(
            model=MODEL,
            max_tokens=1500,  # 总结类回答不需要 4000；输出 token 最贵
            system=SYSTEM,
            tools=TOOLS,
            messages=messages,
            output_config={"effort": "low"},  # 练习用低 effort，省 token
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",  # 模型拒答时由服务器自动换备用模型重试
        )
        # 记录这一步的 token 用量（积分透明）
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
            raise RuntimeError("Claude 拒绝了这个请求")
        if response.stop_reason == "max_tokens":
            # 不静默返回半截结果
            raise RuntimeError("回答超过 max_tokens 上限被截断，已停止")
        if response.stop_reason != "tool_use":
            # end_turn：任务结束，取出文字结果
            text = "".join(b.text for b in response.content if b.type == "text")
            return {"result": text, "input_tokens": total_in, "output_tokens": total_out}
        # 模型要求调用工具：执行工具，把结果交回模型
        messages.append({"role": "assistant", "content": response.content})
        tool_results: list[dict] = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            url = block.input.get("url", "")
            if url in fetched:
                await emit({"type": "step", "step": step, "message": f"复用已抓取的 {url}"})
                tool_results.append(
                    {"type": "tool_result", "tool_use_id": block.id, "content": fetched[url]}
                )
                continue
            await emit({"type": "step", "step": step, "message": f"正在打开 {url}"})
            try:
                content = await fetch(url)
                fetched[url] = content
                tool_results.append(
                    {"type": "tool_result", "tool_use_id": block.id, "content": content}
                )
            except Exception as exc:  # 工具失败不让整个任务崩溃，把错误告诉模型
                await emit({"type": "step", "step": step, "message": f"打开失败：{exc}"})
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": f"Error: {exc}",
                        "is_error": True,
                    }
                )
        messages.append({"role": "user", "content": tool_results})
    raise RuntimeError(f"超过 {MAX_STEPS} 轮仍未完成，已停止")
