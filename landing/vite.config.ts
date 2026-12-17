import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
import { cpSync, existsSync, mkdirSync } from "node:fs";
import { fileURLToPath, URL } from "node:url";
import { resolve } from "node:path";

const widgetDist = fileURLToPath(new URL("../widget/dist", import.meta.url));

function copyWidgetBundle(): Plugin {
  return {
    name: "copy-widget-bundle",
    closeBundle() {
      const outDir = resolve(fileURLToPath(new URL(".", import.meta.url)), "dist");
      if (!existsSync(widgetDist)) return;
      mkdirSync(outDir, { recursive: true });
      cpSync(widgetDist, outDir, { recursive: true });
    },
  };
}

export default defineConfig({
  plugins: [react(), copyWidgetBundle()],
  envDir: "..",
  resolve: {
    alias: {
      "@": fileURLToPath(new URL("./src", import.meta.url)),
    },
  },
  server: { port: 5174 },
  preview: { port: 4174 },
  build: { outDir: "dist", target: "es2020" },
});
