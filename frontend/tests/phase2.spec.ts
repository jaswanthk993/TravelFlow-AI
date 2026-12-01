import { expect, test } from "@playwright/test";

test("Phase 2 onboarding, profile editing, and explicit vs inferred preference management", async ({
  page,
}) => {
  const consoleErrors: string[] = [];
  const pageErrors: string[] = [];

  page.on("console", (msg) => {
    if (msg.type() === "error") consoleErrors.push(msg.text());
  });
  page.on("pageerror", (err) => pageErrors.push(err.message));

  await page.goto("/onboarding");

  await expect(page.getByRole("heading", { name: "Traveller Onboarding" })).toBeVisible();

  // Fill and submit onboarding with travel notes that trigger agent inference
  const uniqueEmail = `e2e.${Date.now()}@travelflow.local`;
  await page.getByLabel("Full Name").fill("Neha Kapoor");
  await page.getByLabel("Email Address").fill(uniqueEmail);
  await page.getByLabel("Home City").fill("Pune");
  await page.getByLabel("Optional Travel Notes (Agent Preference Inference)").fill(
    "Prefer metro transit and indoor venues during midday heat."
  );

  await page.getByRole("button", { name: "Save Profile & Preferences" }).click();
  await expect(page.getByText(/Profile Saved for Neha Kapoor/i)).toBeVisible();

  // Navigate to Preferences and verify Explicit vs Inferred distinction
  await page.getByRole("link", { name: "Review & Edit Preferences" }).click();
  await expect(page.getByRole("heading", { name: "Personal Preferences" })).toBeVisible();

  await expect(page.getByRole("button", { name: /Explicit \(/ })).toBeVisible();
  await expect(page.getByRole("button", { name: /Inferred \(/ })).toBeVisible();

  // Add an explicit preference
  await page.getByLabel("Key").fill("halal_dining");
  await page.getByLabel("Preference Value / Description").fill("Halal certified restaurants");
  await page.getByRole("button", { name: "Add Explicit Preference" }).click();
  await expect(page.getByText('Added explicit preference "halal_dining".')).toBeVisible();
  await expect(page.getByText("Halal certified restaurants")).toBeVisible();

  // Edit the newly added preference
  await page.getByRole("button", { name: "Edit halal_dining" }).click();
  await page.getByRole("textbox", { name: "Edit value for halal_dining" }).fill("Verified Halal Dining");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByText("Verified Halal Dining")).toBeVisible();

  // Delete the preference
  await page.getByRole("button", { name: "Delete halal_dining" }).click();
  await expect(page.getByText("Preference deleted.")).toBeVisible();

  // Check Profile page editing
  await page.getByRole("link", { name: /Traveller Profile/i }).first().click();
  await expect(page.getByRole("heading", { name: "Traveller Profile" })).toBeVisible();
  await page.getByLabel("Home City").fill("Hyderabad");
  await page.getByRole("button", { name: "Save Profile Changes" }).click();
  await expect(page.getByText(/Updated profile for Neha Kapoor/i)).toBeVisible();

  expect(consoleErrors).toEqual([]);
  expect(pageErrors).toEqual([]);
});
