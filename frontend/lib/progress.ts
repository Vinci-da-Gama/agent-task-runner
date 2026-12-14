// 纯函数：把后端推来的一条事件，合并进页面状态。方便用 Vitest 测试。
// 除了 started，每条事件都带 seq（序号），用来断线重连后补齐和去重。
export type AgentEvent =
  | { type: "started"; task_id: string }
  | { type: "step"; seq?: number; step: number; message: string }
  | { type: "tokens"; seq?: number; step: number; input_tokens: number; output_tokens: number }
  | { type: "done"; seq?: number; result: string; input_tokens: number; output_tokens: number }
  | { type: "error"; seq?: number; message: string };

export type TaskState = {
  status: "idle" | "running" | "done" | "failed";
  taskId: string | null;
  lastSeq: number; // 已经处理到第几条事件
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
  // 重连时可能收到处理过的事件：序号不比 lastSeq 大就忽略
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
      return { ...next, status: "failed", logs: [...state.logs, "错误：" + e.message] };
  }
}

// Claude Opus 5.5 价格：输入 $4 / 百万 token，输出 $20 / 百万 token
export function estimateCostUSD(inputTokens: number, outputTokens: number): number {
  return (inputTokens * 4 + outputTokens * 20) / 1_000_000;
}
