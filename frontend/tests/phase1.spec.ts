import { expect, test } from "@playwright/test";

test("Phase 1 UI shell connects to FastAPI backend and navigates modules cleanly", async ({
  page,
}) => {
  const consoleErrors: string[] = [];
  const pageErrors: string[] = [];

  page.on("console", (msg) => {
    if (msg.type() === "error") {
      consoleErrors.push(msg.text());
    }
  });
  page.on("pageerror", (err) => {
    pageErrors.push(err.message);
  });

  await page.goto("/");

  await expect(page.getByRole("heading", { name: "Welcome to TravelFlow AI" })).toBeVisible();
  await expect(page.getByText("API Live")).toBeVisible();
  await expect(page.getByRole("heading", { name: "20 Tables" })).toBeVisible();
  await expect(page.getByText("Connected", { exact: true })).toBeVisible();

  // Verify Refresh button actually works
  await page.getByRole("button", { name: "Refresh Live Status" }).click();
  await expect(page.getByRole("heading", { name: "20 Tables" })).toBeVisible();

  // Navigate to a Phase 5 roadmap module page and verify honest roadmap view + return link
  await page.getByRole("link", { name: /Travel Assistant/i }).first().click();
  await expect(page.getByRole("heading", { name: "Personal Travel Assistant" })).toBeVisible();
  await expect(page.getByText("Scheduled for Phase 5")).toBeVisible();

  await page.getByRole("link", { name: /Back to Dashboard/i }).click();
  await expect(page.getByRole("heading", { name: "Welcome to TravelFlow AI" })).toBeVisible();

  expect(consoleErrors).toEqual([]);
  expect(pageErrors).toEqual([]);
});
