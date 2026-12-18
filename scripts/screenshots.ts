import { mkdirSync } from "node:fs";
import { chromium, type BrowserContext, type Page } from "@playwright/test";

const BASE = process.env.DASHBOARD_URL || "http://localhost:4173";
const EMAIL = process.env.DEMO_OWNER_EMAIL || "owner@demo.local";
const PASSWORD = process.env.DEMO_OWNER_PASSWORD || "demo-pass-1234";

const SCREENS = [
  { name: "home", path: "/" },
  { name: "inbox", path: "/inbox" },
  { name: "knowledge-gaps", path: "/knowledge-gaps" },
  { name: "knowledge", path: "/knowledge" },
  { name: "analytics", path: "/analytics" },
  { name: "connections", path: "/connections" },
  { name: "connection-mapping", path: "/connections" },
  { name: "settings", path: "/settings" },
];
const VIEWPORTS = [
  { width: 375, height: 812 },
  { width: 768, height: 1024 },
  { width: 1280, height: 900 },
];
const THEMES = ["light", "dark"] as const;
const LANGS = ["en", "bn"] as const;

async function login(page: Page) {
  await page.goto(`${BASE}/login`, { waitUntil: "networkidle" });
  await page.locator("#login-email").fill(EMAIL);
  await page.locator("#login-password").fill(PASSWORD);
  await page.getByRole("button", { name: /sign in|সাইন ইন/i }).click();
  await page.waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 15000 });
}

async function prepareScreen(page: Page, name: string) {
  if (name === "inbox") {
    const ticket = page.locator("ul li button").first();
    if ((await ticket.count()) > 0) {
      await ticket.click();
      await page.waitForTimeout(700);
      const bot = page.locator('[role="log"] button[aria-pressed]').first();
      if ((await bot.count()) > 0) {
        await bot.click();
        await page.waitForTimeout(300);
      }
    }
  }
  if (name === "analytics") {
    await page.waitForTimeout(800);
  }
  if (name === "connection-mapping") {
    const review = page.getByRole("button", { name: /Review mapping|ম্যাপিং যাচাই|Go live|লাইভ করুন/ }).first();
    if ((await review.count()) > 0) {
      await review.click();
      await page.waitForTimeout(900);
    } else {
      const connect = page.getByRole("button", { name: /Connect a repository|রিপোজিটরি যুক্ত করুন/ }).first();
      if ((await connect.count()) > 0) await connect.click();
      await page.waitForTimeout(300);
    }
  }
}

async function main() {
  const browser = await chromium.launch();
  for (const lang of LANGS) {
    for (const theme of THEMES) {
      for (const viewport of VIEWPORTS) {
        const context: BrowserContext = await browser.newContext({
          viewport,
          colorScheme: theme,
          reducedMotion: "reduce",
        });
        await context.addInitScript(
          ({ lang: l, theme: t }) => {
            localStorage.setItem("asc.lang", l);
            localStorage.setItem("asc.theme", t);
          },
          { lang, theme },
        );
        const page = await context.newPage();
        const dir = `docs/screenshots/dashboard/${lang}/${theme}`;
        mkdirSync(dir, { recursive: true });
        await page.goto(`${BASE}/login`, { waitUntil: "networkidle" });
        await page.waitForTimeout(300);
        await page.screenshot({ path: `${dir}/login-${viewport.width}.png` });
        await login(page);
        for (const screen of SCREENS) {
          await page.goto(`${BASE}${screen.path}`, { waitUntil: "networkidle" });
          await page.evaluate(() => document.fonts.ready);
          await prepareScreen(page, screen.name);
          await page.waitForTimeout(400);
          await page.screenshot({ path: `${dir}/${screen.name}-${viewport.width}.png` });
        }
        await context.close();
      }
    }
  }
  await browser.close();
  console.log("Dashboard screenshots saved to docs/screenshots/dashboard/");
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
