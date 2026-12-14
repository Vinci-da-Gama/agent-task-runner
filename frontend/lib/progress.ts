// 纯函数：把后端推来的一条事件，合并进页面状态。方便用 Vitest 测试。
export type AgentEvent =
  | { type: "step"; step: number; message: string }
  | { type: "tokens"; step: number; input_tokens: number; output_tokens: number }
  | { type: "done"; result: string; input_tokens: number; output_tokens: number }
  | { type: "error"; message: string };

export type TaskState = {
  status: "idle" | "running" | "done" | "failed";
  logs: string[];
  inputTokens: number;
  outputTokens: number;
  result: string;
};

export const initialState: TaskState = {
  status: "idle",
  logs: [],
  inputTokens: 0,
  outputTokens: 0,
  result: "",
};

export function applyEvent(state: TaskState, e: AgentEvent): TaskState {
  switch (e.type) {
    case "step":
      return { ...state, status: "running", logs: [...state.logs, e.message] };
    case "tokens":
      return {
        ...state,
        inputTokens: state.inputTokens + e.input_tokens,
        outputTokens: state.outputTokens + e.output_tokens,
      };
    case "done":
      return { ...state, status: "done", result: e.result };
    case "error":
      return { ...state, status: "failed", logs: [...state.logs, "错误：" + e.message] };
  }
}

// Claude Opus 5.5 价格：输入 $4 / 百万 token，输出 $20 / 百万 token
export function estimateCostUSD(inputTokens: number, outputTokens: number): number {
  return (inputTokens * 4 + outputTokens * 20) / 1_000_000;
}
