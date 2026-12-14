"use client";

import Link from "next/link";
import { useReducer, useState } from "react";
import { AgentEvent, applyEvent, estimateCostUSD, initialState } from "@/lib/progress";

const WS_URL = process.env.NEXT_PUBLIC_WS_URL ?? "ws://localhost:8000/ws";

export default function Home() {
  const [prompt, setPrompt] = useState(
    "请分别总结这两个网页：https://example.com https://www.python.org",
  );
  const [state, dispatch] = useReducer(
    (s: typeof initialState, e: AgentEvent | "reset") =>
      e === "reset" ? initialState : applyEvent(s, e),
    initialState,
  );

  function start() {
    dispatch("reset");
    const ws = new WebSocket(WS_URL);
    ws.onopen = () => ws.send(JSON.stringify({ prompt }));
    ws.onmessage = (msg) => dispatch(JSON.parse(msg.data) as AgentEvent);
    ws.onerror = () => dispatch({ type: "error", message: "连接后端失败，后端启动了吗？" });
  }

  const running = state.status === "running";

  return (
    <main className="mx-auto max-w-2xl p-8 space-y-4">
      <h1 className="text-2xl font-bold">Agent Task Runner</h1>
      <textarea
        className="w-full border rounded p-2 h-24"
        value={prompt}
        onChange={(e) => setPrompt(e.target.value)}
      />
      <button
        className="bg-black text-white rounded px-4 py-2 disabled:opacity-50"
        onClick={start}
        disabled={running}
      >
        {running ? "运行中…" : "开始任务"}
      </button>
      <section>
        <h2 className="font-semibold">实时进度（{state.status}）</h2>
        <ol className="list-decimal pl-6 text-sm">
          {state.logs.map((line, i) => (
            <li key={i}>{line}</li>
          ))}
        </ol>
      </section>
      <p className="text-sm">
        本任务用量：输入 {state.inputTokens} tokens，输出 {state.outputTokens} tokens， 约 $
        {estimateCostUSD(state.inputTokens, state.outputTokens).toFixed(4)}
      </p>
      {state.result && (
        <pre className="whitespace-pre-wrap border rounded p-3 text-sm">{state.result}</pre>
      )}
      <Link className="underline text-sm" href="/history">
        查看历史任务 →
      </Link>
    </main>
  );
}
