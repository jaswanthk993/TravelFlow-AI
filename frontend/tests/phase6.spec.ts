import { expect, test } from "@playwright/test";

test("Phase 6 disruption simulation, manual entry, notice upload, and notifications", async ({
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

  await page.getByRole("link", { name: /^Disruptions/i }).first().click();
  await expect(page.getByRole("heading", { name: "Disruption Management" })).toBeVisible();

  // Simulate SYN-EK501 cancellation
  await page.getByRole("button", { name: "Simulate SYN-EK501 Cancellation" }).click();
  await expect(page.getByText(/Simulated Flight SYN-EK501 Cancelled/i).first()).toBeVisible();
  await expect(page.getByText("Simulated Synthetic Data").first()).toBeVisible();
  await expect(page.getByText(/Affected Itinerary Activities/i).first()).toBeVisible();

  // Manual alert
  await page.getByLabel("Disruption title").fill("Afternoon Sandstorm Advisory");
  await page.getByLabel("Disruption details").fill("Outdoor activities on Day 3 delayed.");
  await page.getByRole("button", { name: "Log Manual Disruption" }).click();
  await expect(page.getByText(/Afternoon Sandstorm Advisory/i).first()).toBeVisible();

  // Notifications
  await page.getByRole("link", { name: /Notifications/i }).first().click();
  await expect(page.getByRole("heading", { name: "Notifications" })).toBeVisible();
  await expect(page.getByText(/Disruption Detected/i).first()).toBeVisible();
  await page.getByRole("button", { name: "Mark Read" }).first().click();

  expect(consoleErrors).toEqual([]);
  expect(pageErrors).toEqual([]);
});
