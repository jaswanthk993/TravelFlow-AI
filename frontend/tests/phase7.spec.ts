import { expect, test } from "@playwright/test";

test("Phase 7 itinerary replanning comparison, approval workflow, and version preservation", async ({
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
  await page.getByRole("button", { name: "Simulate SYN-EK501 Cancellation" }).click();
  await expect(page.getByText(/Simulated Flight SYN-EK501 Cancelled/i).first()).toBeVisible();

  // Navigate to Replanning
  await page.getByRole("link", { name: /Open Itinerary Replanning/i }).click();
  await expect(page.getByRole("heading", { name: "Itinerary Replanning" })).toBeVisible();

  await page.getByRole("button", { name: "Generate Recovery Options" }).click();
  await expect(page.getByText(/Generated 2 alternative recovery itineraries/i)).toBeVisible();
  await expect(page.getByText(/Rebook Next Flight & Preserve Activities/i)).toBeVisible();

  // Approve Option A via confirmation dialog
  await page.getByRole("button", { name: "Approve Option" }).first().click();
  await page.getByLabel("Decision note").fill("Approved rebooked afternoon flight");
  await page.getByRole("button", { name: "Confirm Approval" }).click();
  await expect(page.getByText(/Approved revised itinerary!/i)).toBeVisible();

  // Verify Approvals page shows approved status
  await page.getByRole("link", { name: /^Approvals/i }).first().click();
  await expect(page.getByRole("heading", { name: "Approval Management" })).toBeVisible();
  await expect(page.getByText("Approved rebooked afternoon flight").first()).toBeVisible();

  // Verify Itinerary preserves v1 and activates the approved revised version (v2 or v3)
  await page.getByRole("link", { name: /^Itinerary/i }).first().click();
  await expect(page.getByText(/Version v[23]/i).first()).toBeVisible();
  await expect(page.getByLabel("Select itinerary version")).toContainText("v1 (superseded)");

  expect(consoleErrors).toEqual([]);
  expect(pageErrors).toEqual([]);
});
