import { expect, test } from "@playwright/test";

test("Phase 5 personal travel assistant and multi-agent orchestrator execution history", async ({
  page,
}) => {
  const consoleErrors: string[] = [];
  const pageErrors: string[] = [];

  page.on("console", (msg) => {
    if (msg.type() === "error") consoleErrors.push(msg.text());
  });
  page.on("pageerror", (err) => pageErrors.push(err.message));

  await page.goto("/trips/new");
  await page.getByRole("button", { name: "Generate 5-Day Dubai Demo Trip" }).click();
  await expect(page.getByText(/Itinerary Ready: Dubai 5-Day Autonomous Demo Trip/i)).toBeVisible();

  // Travel Assistant page
  await page.getByRole("link", { name: /Travel Assistant/i }).first().click();
  await expect(page.getByRole("heading", { name: "Personal Travel Assistant" })).toBeVisible();
  await expect(page.getByText("Pre-Trip Travel Checklist")).toBeVisible();
  await expect(page.getByText("Smart Packing List")).toBeVisible();
  await expect(page.getByText("Daily Schedule Digest")).toBeVisible();

  // Toggle a checklist item
  await page.getByRole("button", { name: /Verify passport validity/i }).click();

  // Agent Execution History page
  await page.getByRole("link", { name: /Agent Activity/i }).first().click();
  await expect(
    page.getByRole("heading", { name: /Agent Execution History & Orchestrator/i })
  ).toBeVisible();
  await expect(page.getByText(/Registered Specialised Agents \(6\)/i)).toBeVisible();

  await page.getByRole("button", { name: "Execute Multi-Agent Run" }).click();
  await expect(page.getByText(/Orchestrator run finished with status 'completed'/i)).toBeVisible();
  await expect(page.getByText(/#1 budget_management_agent/i).first()).toBeVisible();

  expect(consoleErrors).toEqual([]);
  expect(pageErrors).toEqual([]);
});
