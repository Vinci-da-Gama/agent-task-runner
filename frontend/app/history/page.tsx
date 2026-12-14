// 服务端组件：在服务器上请求后端，HTML 里直接带数据（SSR），搜索引擎能抓到。
import Link from "next/link";
import { Suspense } from "react";

type Task = {
  id: string;
  prompt: string;
  status: string;
  input_tokens: number;
  output_tokens: number;
  created_at: string;
};

async function TaskList() {
  const api = process.env.API_URL ?? "http://localhost:8000";
  let tasks: Task[] = [];
  try {
    tasks = await fetch(`${api}/tasks`, { cache: "no-store" }).then((r) => r.json());
  } catch {
    // 后端没开时页面也能显示
  }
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

export default function History() {
  return (
    <main className="mx-auto max-w-2xl p-8 space-y-3">
      <h1 className="text-2xl font-bold">历史任务</h1>
      <Suspense fallback={<p>加载中…</p>}>
        <TaskList />
      </Suspense>
      <Link
        className="inline-block py-2 underline text-sm focus-visible:outline focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-blue-600"
        href="/"
      >
        ← 返回
      </Link>
    </main>
  );
}
