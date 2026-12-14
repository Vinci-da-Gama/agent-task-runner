// 历史页的纯展示组件（不请求数据，方便单测和无障碍检查）。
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
  if (tasks.length === 0) return <p>还没有任务（或没配置 Supabase）。</p>;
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
      <h1 className="text-2xl font-bold">历史任务</h1>
      {/* 加载中的提示会被读屏软件朗读（WCAG 4.1.3 状态消息） */}
      <Suspense fallback={<p role="status">加载中…</p>}>{children}</Suspense>
      <Link className={`inline-block py-2 underline text-sm ${focusRing}`} href="/">
        ← 返回
      </Link>
    </main>
  );
}
