import { expect, test } from "@playwright/test";

test("Phase 4 budget tracking, overrun analysis, and Leaflet interactive map", async ({ page }) => {
  const consoleErrors: string[] = [];
  const pageErrors: string[] = [];

  page.on("console", (msg) => {
    if (msg.type() === "error") consoleErrors.push(msg.text());
  });
  page.on("pageerror", (err) => pageErrors.push(err.message));

  // Ensure a trip exists
  await page.goto("/trips/new");
  await page.getByRole("button", { name: "Generate 5-Day Dubai Demo Trip" }).click();
  await expect(page.getByText(/Itinerary Ready: Dubai 5-Day Autonomous Demo Trip/i)).toBeVisible();

  // Budget page
  await page.getByRole("link", { name: /^Budget/i }).first().click();
  await expect(page.getByRole("heading", { name: "Budget Management" })).toBeVisible();
  await expect(page.getByText("₹60,000").first()).toBeVisible();

  await page.getByLabel("Description").fill("Metro Nol Pass");
  await page.getByLabel("Amount (₹ INR)").fill("1100");
  await page.getByRole("button", { name: "Add Expense" }).click();
  await expect(page.getByText(/Recorded actual expense "Metro Nol Pass"/i)).toBeVisible();

  await page.getByRole("button", { name: "Run Budget Agent" }).click();
  await expect(page.getByText(/Budget utilization is|Budget agent analyzed/i)).toBeVisible();

  // Delete expense cleanly
  await page.getByRole("button", { name: "Delete expense Metro Nol Pass" }).click();
  await expect(page.getByText("Expense deleted and budget totals updated.")).toBeVisible();

  // Interactive Map page
  await page.getByRole("link", { name: /Interactive Map/i }).first().click();
  await expect(page.getByRole("heading", { name: "Interactive Map" })).toBeVisible();
  await expect(page.getByTestId("leaflet-map-canvas")).toBeVisible();
  await expect(page.getByRole("button", { name: /Day 1/i })).toBeVisible();
  await page.getByRole("button", { name: /Day 1/i }).click();
  await expect(page.getByText("Route Stops")).toBeVisible();

  expect(consoleErrors).toEqual([]);
  expect(pageErrors).toEqual([]);
});
