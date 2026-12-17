import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  timeout: 45_000,
  fullyParallel: false,
  use: { headless: true, viewport: { width: 1280, height: 900 }, reducedMotion: "reduce" },
  reporter: [["list"]],
});
