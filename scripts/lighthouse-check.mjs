// Lighthouse gate for the built landing page (preview on http://localhost:4174).
// Usage: node scripts/lighthouse-check.mjs
// Requires: landing preview server running (`npm run preview --workspace landing`) and `lighthouse` installed.
const URL_TO_TEST = process.env.LANDING_URL || "http://localhost:4174/";
const THRESHOLD = Number(process.env.LIGHTHOUSE_THRESHOLD || 90);

let lighthouse;
let chromeLauncher;
try {
  lighthouse = (await import("lighthouse")).default;
  chromeLauncher = await import("chrome-launcher");
} catch {
  console.error(
    "lighthouse/chrome-launcher are not installed. Run `npm install -D lighthouse chrome-launcher` at the repo root, then re-run this script.",
  );
  process.exit(1);
}

const chrome = await chromeLauncher.launch({ chromeFlags: ["--headless=new", "--no-sandbox"] });
try {
  const result = await lighthouse(
    URL_TO_TEST,
    { port: chrome.port, output: "json", logLevel: "error", onlyCategories: ["performance", "accessibility", "best-practices", "seo"] },
    undefined,
  );
  const categories = result.lhr.categories;
  const scores = {};
  let failed = false;
  for (const key of ["performance", "accessibility", "best-practices", "seo"]) {
    const score = Math.round((categories[key]?.score ?? 0) * 100);
    scores[key] = score;
    if (score < THRESHOLD) failed = true;
  }
  console.log("Landing Lighthouse scores:", JSON.stringify(scores));
  if (failed) {
    console.error(`One or more Lighthouse categories scored below ${THRESHOLD}.`);
    process.exit(1);
  }
  console.log(`Lighthouse gate passed (all four categories >= ${THRESHOLD}).`);
} finally {
  await chrome.kill();
}
