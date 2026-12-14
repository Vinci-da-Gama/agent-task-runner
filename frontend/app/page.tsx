"use client";

import Link from "next/link";
import { useReducer, useState } from "react";
import { AgentEvent, applyEvent, estimateCostUSD, initialState } from "@/lib/progress";

const WS_URL = process.env.NEXT_PUBLIC_WS_URL ?? "ws://localhost:8000/ws";

// 键盘聚焦时显示清楚的蓝色外框（WCAG 2.4.7 焦点可见）
const focusRing =
  "focus-visible:outline focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-blue-600";

const statusText = { idle: "未开始", running: "运行中", done: "已完成", failed: "失败" };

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
  const latest = state.logs[state.logs.length - 1] ?? "";

  return (
    <main className="mx-auto max-w-2xl p-8 space-y-4">
      <h1 className="text-2xl font-bold">Agent Task Runner</h1>
      {/* 每个输入框都要有看得见的文字标签（WCAG 1.3.1 / 3.3.2） */}
      <label htmlFor="prompt" className="block font-medium">
        任务内容
      </label>
      <textarea
        id="prompt"
        className={`w-full border rounded p-2 h-24 ${focusRing}`}
        value={prompt}
        onChange={(e) => setPrompt(e.target.value)}
      />
      {/* 用真正的 <button>，键盘 Tab + 回车就能用；高度 ≥ 24px（WCAG 2.5.8） */}
      <button
        type="button"
        className={`bg-black text-white rounded px-4 py-2 min-h-11 disabled:opacity-50 ${focusRing}`}
        onClick={start}
        disabled={running}
      >
        {running ? "运行中…" : "开始任务"}
      </button>
      {/* 读屏软件会自动朗读这里的变化（WCAG 4.1.3 状态消息） */}
      <p role="status" className="font-medium">
        状态：{statusText[state.status]}
        {latest && `。${latest}`}
      </p>
      <section aria-labelledby="progress-title" aria-busy={running}>
        <h2 id="progress-title" className="font-semibold">
          实时进度
        </h2>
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
        <section aria-labelledby="result-title">
          <h2 id="result-title" className="font-semibold">
            结果
          </h2>
          <pre className="whitespace-pre-wrap border rounded p-3 text-sm">{state.result}</pre>
        </section>
      )}
      <Link className={`inline-block py-2 underline text-sm ${focusRing}`} href="/history">
        查看历史任务 →
      </Link>
    </main>
  );
}
