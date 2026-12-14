// @vitest-environment jsdom
// 历史页的无障碍检查：用 axe-core 扫描「有数据」和「空态」两种渲染结果。
import { render } from "@testing-library/react";
import axe, { type RunOptions } from "axe-core";
import { expect, it } from "vitest";
import { HistoryLayout, TaskList } from "./history-view";

const AXE_OPTIONS: RunOptions = {
  runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] },
  rules: { "color-contrast": { enabled: false } }, // jsdom 算不出颜色，对比度用浏览器检查
};

const sampleTask = {
  id: "1",
  prompt: "总结 https://example.com",
  status: "done",
  input_tokens: 10,
  output_tokens: 5,
  created_at: "2026-01-01T00:00:00Z",
};

async function violations(ui: React.ReactElement) {
  const { container } = render(ui);
  const results = await axe.run(container, AXE_OPTIONS);
  return results.violations.map((v) => `${v.id}: ${v.help}`);
}

it("history page with tasks has no WCAG 2.2 A/AA violations", async () => {
  const ui = (
    <HistoryLayout>
      <TaskList tasks={[sampleTask]} />
    </HistoryLayout>
  );
  expect(await violations(ui)).toEqual([]);
});

it("history page empty state has no WCAG 2.2 A/AA violations", async () => {
  const ui = (
    <HistoryLayout>
      <TaskList tasks={[]} />
    </HistoryLayout>
  );
  expect(await violations(ui)).toEqual([]);
});
