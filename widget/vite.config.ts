import react from "@vitejs/plugin-react";
import { fileURLToPath, URL } from "node:url";
import { defineConfig } from "vite";

// Launcher bootstrap only: classic IIFE script, no React, budget <= 8 KB gzip.
export default defineConfig({
  plugins: [react()],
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
  build: {
    outDir: "dist",
    emptyOutDir: true,
    target: "es2020",
    cssCodeSplit: false,
    lib: {
      entry: "src/bootstrap.ts",
      name: "AscWidget",
      formats: ["iife"],
      fileName: () => "widget.js",
    },
    rollupOptions: {
      output: { inlineDynamicImports: true },
    },
  },
});
