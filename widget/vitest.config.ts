import { fileURLToPath, URL } from "node:url";
import { defineConfig } from "vitest/config";

export default defineConfig({
  esbuild: { jsx: "automatic" },
  resolve: {
    alias: {
      "@design-contrast": fileURLToPath(
        new URL("../packages/design/src/lib/contrast.ts", import.meta.url),
      ),
      "@design-tokens.css": fileURLToPath(
        new URL("../packages/design/src/tokens.css", import.meta.url),
      ),
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
    css: false,
  },
});
