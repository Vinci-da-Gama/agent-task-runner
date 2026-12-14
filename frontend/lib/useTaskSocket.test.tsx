// @vitest-environment jsdom
// 用假的 WebSocket 测试「开任务 / 断线重连补齐 / 去重 / 刷新恢复」。
import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { MAX_RETRIES, RETRY_DELAY_MS, SAVED_TASK, useTaskSocket } from "./useTaskSocket";

class FakeWebSocket {
  static instances: FakeWebSocket[] = [];
  url: string;
  sent: string[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((msg: { data: string }) => void) | null = null;
  onclose: (() => void) | null = null;
  onerror: (() => void) | null = null;

  constructor(url: string) {
    this.url = url;
    FakeWebSocket.instances.push(this);
  }

  send(data: string) {
    this.sent.push(data);
  }

  close() {}

  // 测试里手动触发这些事件
  open() {
    this.onopen?.();
  }

  emit(event: unknown) {
    this.onmessage?.({ data: JSON.stringify(event) });
  }

  serverClose() {
    this.onclose?.();
  }
}

beforeEach(() => {
  FakeWebSocket.instances = [];
  localStorage.clear();
  vi.useFakeTimers();
  vi.stubGlobal("WebSocket", FakeWebSocket);
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it("start() sends prompt, saves task id on started, clears it on done and ignores duplicate seq", () => {
  const { result } = renderHook(() => useTaskSocket());

  act(() => result.current.start("总结 https://example.com"));
  const ws = FakeWebSocket.instances[0];
  expect(ws.url).toContain("/ws");

  act(() => ws.open());
  expect(JSON.parse(ws.sent[0])).toEqual({ prompt: "总结 https://example.com" });

  act(() => ws.emit({ type: "started", task_id: "task-1" }));
  expect(localStorage.getItem(SAVED_TASK)).toBe("task-1");

  act(() => ws.emit({ type: "step", seq: 1, step: 1, message: "第 1 轮" }));
  act(() => ws.emit({ type: "step", seq: 1, step: 1, message: "第 1 轮" })); // 重复，应忽略
  act(() => ws.emit({ type: "done", seq: 2, result: "ok", input_tokens: 1, output_tokens: 1 }));
  act(() => ws.serverClose());

  expect(result.current.state.status).toBe("done");
  expect(result.current.state.logs).toEqual(["第 1 轮"]);
  expect(localStorage.getItem(SAVED_TASK)).toBeNull();
  expect(FakeWebSocket.instances).toHaveLength(1); // 任务已结束，不再重连
});

it("reconnects with task_id + last_seq after an unexpected close and does not duplicate rows", () => {
  const { result, unmount } = renderHook(() => useTaskSocket());

  act(() => result.current.start("p"));
  const ws = FakeWebSocket.instances[0];
  act(() => ws.emit({ type: "started", task_id: "task-9" }));
  act(() => ws.emit({ type: "step", seq: 1, step: 1, message: "第 1 轮" }));
  act(() => ws.emit({ type: "step", seq: 2, step: 2, message: "正在打开 https://a.com" }));

  act(() => ws.serverClose()); // 网络断了，但任务还没结束
  expect(FakeWebSocket.instances).toHaveLength(1);

  act(() => {
    vi.advanceTimersByTime(RETRY_DELAY_MS);
  });
  expect(FakeWebSocket.instances).toHaveLength(2);
  const ws2 = FakeWebSocket.instances[1];
  act(() => ws2.open());
  expect(JSON.parse(ws2.sent[0])).toEqual({ task_id: "task-9", last_seq: 2 });

  // 重连后补发：seq 2 是看过的（忽略），seq 3 是新的
  act(() => ws2.emit({ type: "step", seq: 2, step: 2, message: "正在打开 https://a.com" }));
  act(() => ws2.emit({ type: "step", seq: 3, step: 3, message: "正在写总结" }));

  expect(result.current.state.logs).toEqual(["第 1 轮", "正在打开 https://a.com", "正在写总结"]);
  expect(result.current.state.lastSeq).toBe(3);
  unmount();
});

it("gives up after MAX_RETRIES failed reconnects and shows an error", () => {
  const { result } = renderHook(() => useTaskSocket());

  act(() => result.current.start("p"));
  const ws = FakeWebSocket.instances[0];
  act(() => ws.emit({ type: "started", task_id: "task-1" }));
  act(() => ws.serverClose());

  for (let i = 0; i < MAX_RETRIES; i++) {
    act(() => {
      vi.advanceTimersByTime(RETRY_DELAY_MS);
    });
    const latest = FakeWebSocket.instances[FakeWebSocket.instances.length - 1];
    act(() => latest.serverClose());
  }

  expect(FakeWebSocket.instances).toHaveLength(1 + MAX_RETRIES);
  expect(result.current.state.status).toBe("failed");
});

it("replays from seq 0 when a saved task id exists on mount", () => {
  localStorage.setItem(SAVED_TASK, "task-7");
  renderHook(() => useTaskSocket());

  const ws = FakeWebSocket.instances[0];
  act(() => ws.open());
  expect(JSON.parse(ws.sent[0])).toEqual({ task_id: "task-7", last_seq: 0 });
});
