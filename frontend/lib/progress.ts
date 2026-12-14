// Pure functions: merge one event pushed by the backend into the page state.
// Easy to test with Vitest.
// Every event except "started" carries a seq (sequence number), used to replay missed
// events and deduplicate after a reconnect.
export type AgentEvent =
  | { type: "started"; task_id: string }
  | { type: "step"; seq?: number; step: number; message: string }
  | { type: "tokens"; seq?: number; step: number; input_tokens: number; output_tokens: number }
  | { type: "done"; seq?: number; result: string; input_tokens: number; output_tokens: number }
  | { type: "error"; seq?: number; message: string };

export type TaskState = {
  status: "idle" | "running" | "done" | "failed";
  taskId: string | null;
  lastSeq: number; // highest event seq processed so far
  logs: string[];
  inputTokens: number;
  outputTokens: number;
  result: string;
};

export const initialState: TaskState = {
  status: "idle",
  taskId: null,
  lastSeq: 0,
  logs: [],
  inputTokens: 0,
  outputTokens: 0,
  result: "",
};

export function applyEvent(state: TaskState, e: AgentEvent): TaskState {
  if (e.type === "started") {
    return { ...initialState, status: "running", taskId: e.task_id };
  }
  // A reconnect may replay events we already handled: ignore anything not newer than lastSeq
  if (e.seq !== undefined && e.seq <= state.lastSeq) return state;
  const next = { ...state, lastSeq: e.seq ?? state.lastSeq };
  switch (e.type) {
    case "step":
      return { ...next, status: "running", logs: [...state.logs, e.message] };
    case "tokens":
      return {
        ...next,
        status: "running",
        inputTokens: state.inputTokens + e.input_tokens,
        outputTokens: state.outputTokens + e.output_tokens,
      };
    case "done":
      return { ...next, status: "done", result: e.result };
    case "error":
      return { ...next, status: "failed", logs: [...state.logs, "Error: " + e.message] };
  }
}

// Claude Opus 5.5 pricing: $4 per million input tokens, $20 per million output tokens
export function estimateCostUSD(inputTokens: number, outputTokens: number): number {
  return (inputTokens * 4 + outputTokens * 20) / 1_000_000;
}
