import { expect, test } from "@playwright/test";

// Dashboard live specs (seed demo first: python manage.py seed_demo_store --reset; seed_demo_support).
const DASHBOARD = process.env.E2E_DASHBOARD_URL || "http://localhost:5173";
const live = Boolean(process.env.E2E_DASHBOARD_LIVE);

async function login(page: import("@playwright/test").Page) {
  await page.goto(`${DASHBOARD}/login`);
  await page.locator("#login-email").fill(process.env.DEMO_OWNER_EMAIL || "owner@demo.local");
  await page.locator("#login-password").fill(process.env.DEMO_OWNER_PASSWORD || "demo-pass-1234");
  await page.getByRole("button", { name: /sign in/i }).click();
  await page.waitForURL((url) => !url.pathname.startsWith("/login"));
}

test("test_dashboard_inbox_keyboard_only", async ({ page }) => {
  test.skip(!live, "requires seeded dashboard + backend (set E2E_DASHBOARD_LIVE=1)");
  await login(page);
  await page.goto(`${DASHBOARD}/inbox`);
  await page.locator("ul li button").first().click();
  await page.keyboard.press("r");
  await expect(page.locator("textarea").first()).toBeFocused();
  await page.keyboard.press("e");
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
});

test("test_case_18_click_bot_answer_shows_provenance_panel", async ({ page }) => {
  test.skip(!live, "requires seeded dashboard + backend (set E2E_DASHBOARD_LIVE=1)");
  await login(page);
  await page.goto(`${DASHBOARD}/inbox`);
  await page.locator("ul li button").first().click();
  await page.locator('[role="log"] button[aria-pressed]').first().click();
  await expect(page.getByText("Answer provenance")).toBeVisible();
  await expect(page.getByText("Return Policy")).toBeVisible();
  await expect(page.getByText(/93%/)).toBeVisible();
});
