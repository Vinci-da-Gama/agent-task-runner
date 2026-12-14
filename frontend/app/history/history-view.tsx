// Presentational pieces of the history page (no data fetching, easy to test and a11y-check).
import Link from "next/link";
import { ReactNode, Suspense } from "react";
import { focusRing } from "@/lib/ui";

export type Task = {
  id: string;
  prompt: string;
  status: string;
  input_tokens: number;
  output_tokens: number;
  created_at: string;
};

export function TaskList({ tasks }: { tasks: Task[] }) {
  if (tasks.length === 0) return <p>No tasks yet (or Supabase is not configured).</p>;
  return (
    <ul className="space-y-2">
      {tasks.map((t) => (
        <li key={t.id} className="border rounded p-3 text-sm">
          <div className="font-medium">{t.prompt}</div>
          <div>
            {t.status} · {t.input_tokens + t.output_tokens} tokens · {t.created_at}
          </div>
        </li>
      ))}
    </ul>
  );
}

export function HistoryLayout({ children }: { children: ReactNode }) {
  return (
    <main className="mx-auto max-w-2xl p-8 space-y-3">
      <h1 className="text-2xl font-bold">Task history</h1>
      {/* The loading hint is read out by screen readers (WCAG 4.1.3 Status Messages) */}
      <Suspense fallback={<p role="status">Loading…</p>}>{children}</Suspense>
      <Link className={`inline-block py-2 underline text-sm ${focusRing}`} href="/">
        ← Back
      </Link>
    </main>
  );
}
