"use client";

import Link from "next/link";
import { useState } from "react";
import { estimateCostUSD } from "@/lib/progress";
import { focusRing } from "@/lib/ui";
import { useTaskSocket } from "@/lib/useTaskSocket";

const statusText = { idle: "Not started", running: "Running", done: "Done", failed: "Failed" };

export default function Home() {
  const [prompt, setPrompt] = useState(
    "Summarise these two pages: https://example.com https://www.python.org",
  );
  const { state, start } = useTaskSocket();

  const running = state.status === "running";
  const latest = state.logs[state.logs.length - 1] ?? "";

  return (
    <main className="mx-auto max-w-2xl p-8 space-y-4">
      <h1 className="text-2xl font-bold">Agent Task Runner</h1>
      {/* Every input needs a visible text label (WCAG 1.3.1 / 3.3.2) */}
      <label htmlFor="prompt" className="block font-medium">
        Task
      </label>
      <textarea
        id="prompt"
        className={`w-full border rounded p-2 h-24 ${focusRing}`}
        value={prompt}
        onChange={(e) => setPrompt(e.target.value)}
      />
      {/* A real <button>: Tab + Enter works, and it is at least 24px tall (WCAG 2.5.8) */}
      <button
        type="button"
        className={`bg-black text-white rounded px-4 py-2 min-h-11 disabled:opacity-50 ${focusRing}`}
        onClick={() => start(prompt)}
        disabled={running}
      >
        {running ? "Running…" : "Start task"}
      </button>
      {/* Screen readers announce changes here automatically (WCAG 4.1.3 Status Messages) */}
      <p role="status" className="font-medium">
        Status: {statusText[state.status]}
        {latest && `. ${latest}`}
      </p>
      <section aria-labelledby="progress-title" aria-busy={running}>
        <h2 id="progress-title" className="font-semibold">
          Live progress
        </h2>
        <ol className="list-decimal pl-6 text-sm">
          {state.logs.map((line, i) => (
            <li key={i}>{line}</li>
          ))}
        </ol>
      </section>
      <p className="text-sm">
        This task: {state.inputTokens} input tokens, {state.outputTokens} output tokens, ≈ $
        {estimateCostUSD(state.inputTokens, state.outputTokens).toFixed(4)}
      </p>
      {state.result && (
        <section aria-labelledby="result-title">
          <h2 id="result-title" className="font-semibold">
            Result
          </h2>
          <pre className="whitespace-pre-wrap border rounded p-3 text-sm">{state.result}</pre>
        </section>
      )}
      <Link className={`inline-block py-2 underline text-sm ${focusRing}`} href="/history">
        View task history →
      </Link>
    </main>
  );
}
