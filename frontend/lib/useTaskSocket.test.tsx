// @vitest-environment jsdom
// Tests with a fake WebSocket: start a task / reconnect and catch up / dedupe / resume after refresh.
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

  // trigger these events manually from the tests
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

  act(() => result.current.start("Summarise https://example.com"));
  const ws = FakeWebSocket.instances[0];
  expect(ws.url).toContain("/ws");

  act(() => ws.open());
  expect(JSON.parse(ws.sent[0])).toEqual({ prompt: "Summarise https://example.com" });

  act(() => ws.emit({ type: "started", task_id: "task-1" }));
  expect(localStorage.getItem(SAVED_TASK)).toBe("task-1");

  act(() => ws.emit({ type: "step", seq: 1, step: 1, message: "Round 1" }));
  act(() => ws.emit({ type: "step", seq: 1, step: 1, message: "Round 1" })); // duplicate: should be ignored
  act(() => ws.emit({ type: "done", seq: 2, result: "ok", input_tokens: 1, output_tokens: 1 }));
  act(() => ws.serverClose());

  expect(result.current.state.status).toBe("done");
  expect(result.current.state.logs).toEqual(["Round 1"]);
  expect(localStorage.getItem(SAVED_TASK)).toBeNull();
  expect(FakeWebSocket.instances).toHaveLength(1); // task finished: no reconnect
});

it("reconnects with task_id + last_seq after an unexpected close and does not duplicate rows", () => {
  const { result, unmount } = renderHook(() => useTaskSocket());

  act(() => result.current.start("p"));
  const ws = FakeWebSocket.instances[0];
  act(() => ws.emit({ type: "started", task_id: "task-9" }));
  act(() => ws.emit({ type: "step", seq: 1, step: 1, message: "Round 1" }));
  act(() => ws.emit({ type: "step", seq: 2, step: 2, message: "Fetching https://a.com" }));

  act(() => ws.serverClose()); // network dropped, but the task is still running
  expect(FakeWebSocket.instances).toHaveLength(1);

  act(() => {
    vi.advanceTimersByTime(RETRY_DELAY_MS);
  });
  expect(FakeWebSocket.instances).toHaveLength(2);
  const ws2 = FakeWebSocket.instances[1];
  act(() => ws2.open());
  expect(JSON.parse(ws2.sent[0])).toEqual({ task_id: "task-9", last_seq: 2 });

  // after reconnect: seq 2 was already seen (ignored), seq 3 is new
  act(() => ws2.emit({ type: "step", seq: 2, step: 2, message: "Fetching https://a.com" }));
  act(() => ws2.emit({ type: "step", seq: 3, step: 3, message: "Writing the summary" }));

  expect(result.current.state.logs).toEqual([
    "Round 1",
    "Fetching https://a.com",
    "Writing the summary",
  ]);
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
