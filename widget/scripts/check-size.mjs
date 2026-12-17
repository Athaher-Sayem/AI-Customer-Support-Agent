import { gzipSync } from "node:zlib";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative, resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const dist = resolve(here, "..", "dist");
const files = [];
function walk(dir) {
  for (const entry of readdirSync(dir)) {
    const full = join(dir, entry);
    if (statSync(full).isDirectory()) walk(full);
    else if (full.endsWith(".js")) files.push(full);
  }
}
walk(dist);

const LAUNCHER_BUDGET_KB = 8 * 1.15;
const TOTAL_BUDGET_KB = 60;
let launcher = 0;
let total = 0;
console.log("Widget bundle sizes (gzip):");
for (const file of files.sort()) {
  const raw = readFileSync(file);
  const gz = gzipSync(raw, { level: 9 }).length;
  const kb = gz / 1024;
  total += kb;
  if (file.endsWith("widget.js")) launcher = kb;
  console.log(`  ${relative(dist, file).padEnd(24)} ${(raw.length / 1024).toFixed(1)} KB raw  ${kb.toFixed(2)} KB gzip`);
}
console.log(`  launcher: ${launcher.toFixed(2)} KB / ${LAUNCHER_BUDGET_KB.toFixed(2)} KB budget`);
console.log(`  total JS: ${total.toFixed(2)} KB / ${TOTAL_BUDGET_KB} KB budget`);
if (launcher > LAUNCHER_BUDGET_KB || total > TOTAL_BUDGET_KB) {
  console.error("Widget size budget exceeded.");
  process.exit(1);
}
console.log("Widget size budget passed.");
