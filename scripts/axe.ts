import AxeBuilder from "@axe-core/playwright";
import { chromium, type Page } from "@playwright/test";

const BASE = process.env.DASHBOARD_URL || "http://localhost:4173";
const EMAIL = process.env.DEMO_OWNER_EMAIL || "owner@demo.local";
const PASSWORD = process.env.DEMO_OWNER_PASSWORD || "demo-pass-1234";
const ROUTES = [
  "/",
  "/inbox",
  "/knowledge-gaps",
  "/knowledge",
  "/analytics",
  "/connections",
  "/settings",
];

async function login(page: Page) {
  await page.goto(`${BASE}/login`, { waitUntil: "networkidle" });
  await page.locator("#login-email").fill(EMAIL);
  await page.locator("#login-password").fill(PASSWORD);
  await page.getByRole("button", { name: /sign in|সাইন ইন/i }).click();
  await page.waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 15000 });
}

async function main() {
  const browser = await chromium.launch();
  let violations = 0;
  for (const lang of ["en", "bn"] as const) {
    for (const theme of ["light", "dark"] as const) {
      for (const viewport of [
        { width: 375, height: 812 },
        { width: 1280, height: 900 },
      ]) {
        const context = await browser.newContext({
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
        await login(page);
        for (const route of ROUTES) {
          await page.goto(`${BASE}${route}`, { waitUntil: "networkidle" });
          await page.waitForTimeout(500);
          const results = await new AxeBuilder({ page }).analyze();
          const serious = results.violations.filter(
            (v) => v.impact === "serious" || v.impact === "critical",
          );
          for (const violation of serious) {
            violations += 1;
            console.error(
              `[${lang}/${theme}/${viewport.width}${route}] ${violation.impact}: ${violation.id} — ${violation.help} (${violation.nodes.length} nodes)`,
            );
          }
          if (route === "/connections") {
            const review = page
              .getByRole("button", { name: /Review mapping|ম্যাপিং যাচাই/ })
              .first();
            if ((await review.count()) > 0) {
              await review.click();
              await page.waitForTimeout(700);
              const wizardResults = await new AxeBuilder({ page }).analyze();
              for (const violation of wizardResults.violations.filter(
                (v) => v.impact === "serious" || v.impact === "critical",
              )) {
                violations += 1;
                console.error(
                  `[${lang}/${theme}/${viewport.width}${route}#mapping] ${violation.impact}: ${violation.id} — ${violation.help} (${violation.nodes.length} nodes)`,
                );
              }
            }
          }
        }
        await context.close();
      }
    }
  }
  await browser.close();
  if (violations > 0) {
    console.error(`Axe found ${violations} serious/critical violation groups.`);
    process.exit(1);
  }
  console.log("Axe check passed: zero serious or critical violations on key screens.");
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
