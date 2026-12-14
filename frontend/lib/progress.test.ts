import { describe, expect, it } from "vitest";
import { applyEvent, estimateCostUSD, initialState } from "./progress";

describe("applyEvent", () => {
  it("adds step messages to logs", () => {
    const s = applyEvent(initialState, {
      type: "step",
      step: 1,
      message: "正在打开 https://a.com",
    });
    expect(s.status).toBe("running");
    expect(s.logs).toEqual(["正在打开 https://a.com"]);
  });

  it("sums tokens across steps", () => {
    let s = applyEvent(initialState, {
      type: "tokens",
      step: 1,
      input_tokens: 100,
      output_tokens: 10,
    });
    s = applyEvent(s, { type: "tokens", step: 2, input_tokens: 50, output_tokens: 5 });
    expect(s.inputTokens).toBe(150);
    expect(s.outputTokens).toBe(15);
  });

  it("marks failed on error", () => {
    const s = applyEvent(initialState, { type: "error", message: "boom" });
    expect(s.status).toBe("failed");
  });
});

describe("estimateCostUSD", () => {
  it("uses Opus 5.5 prices", () => {
    expect(estimateCostUSD(1_000_000, 0)).toBe(4);
    expect(estimateCostUSD(0, 1_000_000)).toBe(20);
  });
});

describe("reconnect catch-up", () => {
  it("started saves task id", () => {
    const s = applyEvent(initialState, { type: "started", task_id: "abc" });
    expect(s.taskId).toBe("abc");
    expect(s.status).toBe("running");
  });

  it("ignores events it has already seen", () => {
    let s = applyEvent(initialState, { type: "step", seq: 1, step: 1, message: "第 1 个网站" });
    s = applyEvent(s, { type: "step", seq: 1, step: 1, message: "第 1 个网站" }); // 重复
    s = applyEvent(s, { type: "step", seq: 2, step: 2, message: "第 2 个网站" });
    expect(s.logs).toEqual(["第 1 个网站", "第 2 个网站"]);
    expect(s.lastSeq).toBe(2);
  });
});
