// @vitest-environment jsdom
// 自动无障碍检查：用 axe-core 扫描首页，有 WCAG 2.2 A/AA 问题就让测试失败。
import { render } from "@testing-library/react";
import axe from "axe-core";
import { expect, it } from "vitest";
import Home from "./page";

it("home page has no WCAG 2.2 A/AA violations", async () => {
  const { container } = render(<Home />);
  const results = await axe.run(container, {
    runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] },
    rules: { "color-contrast": { enabled: false } }, // jsdom 算不出颜色，对比度改用浏览器检查
  });
  const summary = results.violations.map((v) => `${v.id}: ${v.help}`);
  expect(summary).toEqual([]);
});
