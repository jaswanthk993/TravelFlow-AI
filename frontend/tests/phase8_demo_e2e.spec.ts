import { expect, test } from "@playwright/test";

test("Phase 8 full 10-step Dubai autonomous travel companion demo walkthrough", async ({
  page,
}) => {
  const consoleErrors: string[] = [];
  const pageErrors: string[] = [];

  page.on("console", (msg) => {
    if (msg.type() === "error") consoleErrors.push(msg.text());
  });
  page.on("pageerror", (err) => pageErrors.push(err.message));

  // 1. Load synthetic Dubai demo traveller profile
  await page.goto("/onboarding");
  await page.getByRole("button", { name: "Load Dubai Demo Traveller" }).click();
  await expect(page.getByText(/Profile Saved for Aarav Mehta/i)).toBeVisible();

  // 2. Generate 5-day Dubai trip (₹60,000 budget)
  await page.getByRole("link", { name: /Plan a Trip/i }).first().click();
  await page.getByRole("button", { name: "Generate 5-Day Dubai Demo Trip" }).click();
  await expect(page.getByText(/Itinerary Ready: Dubai 5-Day Autonomous Demo Trip/i)).toBeVisible();

  // 3. Inspect interactive map
  await page.getByRole("link", { name: /Interactive Map/i }).first().click();
  await expect(page.getByTestId("leaflet-map-canvas")).toBeVisible();

  // 4. Inspect budget management
  await page.getByRole("link", { name: /^Budget/i }).first().click();
  await expect(page.getByText("₹60,000").first()).toBeVisible();

  // 5-6. Simulate SYN-EK501 flight cancellation & identify affected activities
  await page.getByRole("link", { name: /^Disruptions/i }).first().click();
  await page.getByRole("button", { name: "Simulate SYN-EK501 Cancellation" }).click();
  await expect(page.getByText(/Affected Itinerary Activities/i).first()).toBeVisible();

  // 7-9. Generate alternative itineraries, compare & approve
  await page.getByRole("link", { name: /Open Itinerary Replanning/i }).click();
  await page.getByRole("button", { name: "Generate Recovery Options" }).click();
  await expect(page.getByText(/Original vs\. Revised Schedule Changes/i).first()).toBeVisible();

  await page.getByRole("button", { name: "Approve Option" }).first().click();
  await page.getByLabel("Decision note").fill("Full 10-step demo approval");
  await page.getByRole("button", { name: "Confirm Approval" }).click();
  await expect(page.getByText(/Approved revised itinerary!/i)).toBeVisible();

  // 10. Verify version preservation & audit history
  await page.getByRole("link", { name: /^Itinerary/i }).first().click();
  await expect(page.getByLabel("Select itinerary version")).toContainText("v1 (superseded)");

  await page.getByRole("link", { name: /Agent Activity/i }).first().click();
  await expect(page.getByText(/Recent Audit Logs/i)).toBeVisible();

  expect(consoleErrors).toEqual([]);
  expect(pageErrors).toEqual([]);
});
