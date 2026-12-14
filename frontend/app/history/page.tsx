// 服务端组件：在服务器上请求后端，HTML 里直接带数据（SSR），搜索引擎能抓到。
import { HistoryLayout, TaskList, type Task } from "./history-view";

async function TaskListFromApi() {
  const api = process.env.API_URL ?? "http://localhost:8000";
  let tasks: Task[] = [];
  try {
    tasks = await fetch(`${api}/tasks`, { cache: "no-store" }).then((r) => r.json());
  } catch {
    // 后端没开时页面也能显示
  }
  return <TaskList tasks={tasks} />;
}

export default function History() {
  return (
    <HistoryLayout>
      <TaskListFromApi />
    </HistoryLayout>
  );
}
