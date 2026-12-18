import { copyFileSync, mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, "..");
const repo = resolve(root, "..");
const out = resolve(root, "dist", "fonts");
mkdirSync(out, { recursive: true });

const fonts = [
  [
    "node_modules/@fontsource-variable/bricolage-grotesque/files/bricolage-grotesque-latin-wght-normal.woff2",
    "bricolage-grotesque-latin-wght-normal.woff2",
  ],
  [
    "node_modules/@fontsource-variable/instrument-sans/files/instrument-sans-latin-wght-normal.woff2",
    "instrument-sans-latin-wght-normal.woff2",
  ],
  [
    "node_modules/@fontsource-variable/jetbrains-mono/files/jetbrains-mono-latin-wght-normal.woff2",
    "jetbrains-mono-latin-wght-normal.woff2",
  ],
  [
    "node_modules/@fontsource/anek-bangla/files/anek-bangla-bengali-400-normal.woff2",
    "anek-bangla-bengali-400-normal.woff2",
  ],
  [
    "node_modules/@fontsource/anek-bangla/files/anek-bangla-bengali-600-normal.woff2",
    "anek-bangla-bengali-600-normal.woff2",
  ],
  [
    "node_modules/@fontsource/anek-bangla/files/anek-bangla-bengali-700-normal.woff2",
    "anek-bangla-bengali-700-normal.woff2",
  ],
];

for (const [source, target] of fonts) {
  copyFileSync(resolve(repo, source), resolve(out, target));
}
console.log(`Copied ${fonts.length} widget font files to dist/fonts/`);
