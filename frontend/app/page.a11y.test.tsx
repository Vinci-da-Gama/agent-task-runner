// @vitest-environment jsdom
// Automated accessibility check: axe-core scans the home page and fails on any WCAG 2.2 A/AA issue.
import { render } from "@testing-library/react";
import axe from "axe-core";
import { expect, it } from "vitest";
import Home from "./page";

it("home page has no WCAG 2.2 A/AA violations", async () => {
  const { container } = render(<Home />);
  const results = await axe.run(container, {
    runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] },
    rules: { "color-contrast": { enabled: false } }, // jsdom cannot compute colours; contrast is checked in a real browser
  });
  const summary = results.violations.map((v) => `${v.id}: ${v.help}`);
  expect(summary).toEqual([]);
});
