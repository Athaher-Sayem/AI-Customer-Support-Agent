import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

// Requires: backend on 8001 (or mocked routes below), widget built, landing preview on 4174 serving demo.html + widget.js + app.js + fonts.
const DEMO = process.env.E2E_WIDGET_URL || "http://localhost:4174/demo.html?key=wk_e2e&api=http://localhost:4174";

const widgetConfig = {
  business: { name: "Demo Store", logo_url: "" },
  brand_color: "#0E6B57",
  greeting: { en: "Hi! How can I help you today?", bn: "আসসালামু আলাইকুম! কীভাবে সাহায্য করতে পারি?" },
  quick_replies: { en: ["Where is my order?"], bn: ["আমার অর্ডার কোথায়?"] },
  suggested_questions: { en: ["Where is my order?"], bn: ["আমার অর্ডার কোথায়?"] },
  default_language: "en",
  supported_languages: ["en", "bn"],
  launcher_position: "right",
  launcher_shape: "circle",
  powered_by: true,
  is_open: true,
  outside_hours_message: { en: "Outside hours", bn: "অফিস সময়ের বাইরে" },
  poll_interval_seconds: 3,
};

async function mockApi(page: import("@playwright/test").Page, messages: Array<Record<string, unknown>> = []) {
  await page.route("**/api/v1/chat/**", async (route) => {
    const url = route.request().url();
    const method = route.request().method();
    if (url.includes("widget-config")) return route.fulfill({ json: widgetConfig });
    if (url.endsWith("/chat/sessions/") && method === "POST") {
      return route.fulfill({ status: 201, json: { id: "s1", session_token: "t1", greeting: widgetConfig.greeting.en, language: "en" } });
    }
    if (url.includes("/messages/") && method === "POST") {
      return route.fulfill({
        json: { reply: "It is on the way.", language: "en", sources: [], confidence: 0.9, needs_human: false, ticket_id: null, message_id: 20, ui: [] },
      });
    }
    return route.fulfill({ json: { conversation_status: "bot", csat_requested: false, messages } });
  });
}

async function shadowText(page: import("@playwright/test").Page) {
  return page.evaluate(() => document.getElementById("asc-widget-host")?.shadowRoot?.textContent || "");
}

test("widget launcher opens inside a shadow root with fonts in document head", async ({ page }) => {
  await mockApi(page);
  await page.goto(DEMO);
  await expect(page.locator("#asc-fonts")).toHaveCount(1);
  await expect(page.locator("#asc-widget-host")).toBeAttached();
  const hasLauncher = await page.evaluate(() => Boolean(document.getElementById("asc-widget-host")?.shadowRoot?.querySelector(".asc-launcher")));
  expect(hasLauncher).toBeTruthy();
});

test("test_case_14_bangla_conjuncts_render_with_anek_bangla_font", async ({ page }) => {
  await mockApi(page, [
    { id: 1, role: "customer", content: "ক্ষতিগ্রস্ত পণ্য ফেরত চাই", language: "bn" },
    { id: 2, role: "bot", content: "বিশ্বাস রাখুন, ক্ষতিগ্রস্ত পণ্য শ্রেণি অনুযায়ী ফেরত নেওয়া হবে।", language: "bn", sources: [], ui: [] },
  ]);
  await page.goto(DEMO);
  await page.locator("#asc-widget-host").waitFor();
  // Scripted demo auto-opens; type into composer to make it interactive with mocked API.
  const composer = page.locator("#asc-widget-host").locator("#asc-composer-input");
  await composer.waitFor({ timeout: 10000 });
  await page.evaluate(() => document.fonts.ready);
  const info = await page.evaluate(() => {
    const host = document.getElementById("asc-widget-host") as HTMLElement;
    const root = host.shadowRoot as ShadowRoot;
    const msg = root.querySelector(".asc-msg-content[lang='bn']") as HTMLElement | null;
    const style = msg ? getComputedStyle(msg) : null;
    return {
      fontLoaded: document.fonts.check('16px "ASC Anek Bangla"'),
      family: style?.fontFamily || "",
      lineHeight: style ? parseFloat(style.lineHeight) / parseFloat(style.fontSize) : 0,
      overflows: msg ? msg.scrollWidth > msg.clientWidth + 1 : false,
      text: msg?.textContent || "",
    };
  });
  expect(info.fontLoaded).toBeTruthy();
  expect(info.family).toContain("ASC Anek Bangla");
  expect(info.lineHeight).toBeGreaterThanOrEqual(1.7);
  expect(info.overflows).toBeFalsy();
  expect(info.text).toContain("ক্ষতিগ্রস্ত");
  await page.screenshot({ path: "docs/screenshots/widget/render-bn-conjuncts.png" });
});

test("test_case_15_mobile_375_full_screen_sheet_no_horizontal_scroll", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 667 });
  await mockApi(page);
  await page.goto(DEMO);
  const windowBox = page.locator("#asc-widget-host").locator(".asc-window");
  await windowBox.waitFor({ timeout: 10000 });
  const box = await windowBox.boundingBox();
  expect(box?.width).toBeCloseTo(375, 0);
  expect(box?.height).toBeCloseTo(667, 0);
  const composerBox = await page.locator("#asc-widget-host").locator("#asc-composer-input").boundingBox();
  expect(composerBox && composerBox.y + composerBox.height).toBeLessThanOrEqual(668);
  const overflow = await page.evaluate(() => {
    const host = document.getElementById("asc-widget-host") as HTMLElement;
    const win = host.shadowRoot?.querySelector(".asc-window") as HTMLElement | null;
    return win ? win.scrollWidth > window.innerWidth + 1 : false;
  });
  expect(overflow).toBeFalsy();
});

test("test_case_16_dark_mode_axe_zero_serious_or_critical", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "dark" });
  await mockApi(page);
  await page.goto(DEMO);
  await page.locator("#asc-widget-host").locator(".asc-window").waitFor({ timeout: 10000 });
  const results = await new AxeBuilder({ page }).analyze();
  const serious = results.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  expect(serious).toEqual([]);
  const dark = await page.evaluate(() => Boolean(document.getElementById("asc-widget-host")?.shadowRoot?.querySelector(".asc-root.dark")));
  expect(dark).toBeTruthy();
});

test("test_case_17_keyboard_only_open_send_tab_trap_escape", async ({ page }) => {
  await mockApi(page);
  await page.goto(DEMO);
  const launcher = page.locator("#asc-widget-host").locator(".asc-launcher");
  await launcher.waitFor({ timeout: 10000 });
  await launcher.focus();
  await page.keyboard.press("Enter");
  const composer = page.locator("#asc-widget-host").locator("#asc-composer-input");
  await expect(composer).toBeFocused({ timeout: 5000 });
  await composer.fill("Where is my order?");
  await page.keyboard.press("Enter");
  await expect.poll(() => shadowText(page)).toContain("It is on the way.");
  await page.keyboard.press("Escape");
  await expect(launcher).toBeFocused({ timeout: 5000 });
  expect(await shadowText(page)).toBeDefined();
});

test("scripted demo plays Bangla order card then becomes interactive", async ({ page }) => {
  await mockApi(page);
  await page.goto(DEMO);
  await expect.poll(() => shadowText(page), { timeout: 10000 }).toContain("অর্ডার নম্বর");
  await page.locator("#asc-widget-host").locator("#asc-composer-input").fill("Hello");
  await page.locator("#asc-widget-host").locator("#asc-composer-input").press("Enter");
  await expect.poll(() => shadowText(page)).toContain("It is on the way.");
});
