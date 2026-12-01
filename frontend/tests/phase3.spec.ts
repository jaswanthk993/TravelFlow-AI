import { expect, test } from "@playwright/test";

test("Phase 3 trip planning, 5-day Dubai itinerary, version preservation, and conflict detection", async ({
  page,
}) => {
  const consoleErrors: string[] = [];
  const pageErrors: string[] = [];

  page.on("console", (msg) => {
    if (msg.type() === "error") consoleErrors.push(msg.text());
  });
  page.on("pageerror", (err) => pageErrors.push(err.message));

  await page.goto("/trips/new");
  await expect(page.getByRole("heading", { name: "Plan a New Trip" })).toBeVisible();

  await page.getByRole("button", { name: "Generate 5-Day Dubai Demo Trip" }).click();
  await expect(page.getByText(/Itinerary Ready: Dubai 5-Day Autonomous Demo Trip/i)).toBeVisible();

  await page.getByRole("link", { name: /Open Full Itinerary/i }).click();
  await expect(page.getByRole("heading", { name: /Day 1:/ })).toBeVisible();
  await expect(page.getByRole("heading", { name: /Day 5:/ })).toBeVisible();
  await expect(page.getByText("Schedule Verified: Zero Conflicts")).toBeVisible();

  // Add a conflicting stop on Day 1 (overlapping SYN-EK501 08:30-09:45)
  await page.getByLabel("Day").selectOption("1");
  await page.getByLabel("Activity Title").fill("Overlap Check Stop");
  await page.getByLabel("Start").fill("08:45");
  await page.getByLabel("End").fill("09:30");
  await page.getByRole("button", { name: "Add Stop to Itinerary" }).click();

  await expect(page.getByText(/Schedule Conflict\(s\) Detected/i)).toBeVisible();

  // Create a new version and verify version selector has v2 and v1
  await page.getByRole("button", { name: "New Version" }).click();
  await expect(page.getByText(/Generated new itinerary version v2/i)).toBeVisible();
  await expect(page.getByText("Schedule Verified: Zero Conflicts")).toBeVisible();

  // Check Trip History
  await page.getByRole("link", { name: /Trip History/i }).first().click();
  await expect(page.getByRole("heading", { name: "Trip History" })).toBeVisible();
  await expect(page.getByText(/2 version\(s\)/i).first()).toBeVisible();

  expect(consoleErrors).toEqual([]);
  expect(pageErrors).toEqual([]);
});
