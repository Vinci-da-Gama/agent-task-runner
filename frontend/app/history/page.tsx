// Server component: fetches from the backend on the server, so the HTML already
// contains the data (SSR) and search engines can read it.
import { HistoryLayout, TaskList, type Task } from "./history-view";

async function TaskListFromApi() {
  const api = process.env.API_URL ?? "http://localhost:8000";
  let tasks: Task[] = [];
  try {
    tasks = await fetch(`${api}/tasks`, { cache: "no-store" }).then((r) => r.json());
  } catch {
    // the page still renders when the backend is down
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
