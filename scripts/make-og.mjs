import { chromium } from "@playwright/test";
import { dirname, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const repo = resolve(here, "..");
const source = resolve(repo, "landing", "og-source.html");
const target = resolve(repo, "landing", "public", "og-image.png");

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1200, height: 630 } });
await page.goto(pathToFileURL(source).href, { waitUntil: "load" });
await page.screenshot({ path: target, type: "png" });
await browser.close();
console.log(`OG image saved to ${target}`);
