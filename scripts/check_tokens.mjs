#!/usr/bin/env node
// Fails if app components hardcode hex / rgb / hsl colors instead of design tokens.
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative, sep } from "node:path";

const ROOT = process.cwd();
const TARGET_DIRS = ["dashboard/src", "widget/src", "landing/src"];
const EXTENSIONS = [".ts", ".tsx", ".css"];
const COLOR_PATTERN = /#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(/g;

function walk(dir) {
  const results = [];
  let entries = [];
  try {
    entries = readdirSync(dir);
  } catch {
    return results;
  }
  for (const entry of entries) {
    const full = join(dir, entry);
    if (statSync(full).isDirectory()) results.push(...walk(full));
    else results.push(full);
  }
  return results;
}

const offenders = [];
for (const target of TARGET_DIRS) {
  for (const file of walk(join(ROOT, target))) {
    const rel = relative(ROOT, file).split(sep).join("/");
    if (!EXTENSIONS.some((ext) => rel.endsWith(ext))) continue;
    if (/\.test\.[tj]sx?$/.test(rel)) continue;
    if (rel.endsWith("tokens.css")) continue;
    const text = readFileSync(file, "utf8");
    const lines = text.split(/\r?\n/);
    lines.forEach((line, index) => {
      const matches = line.match(COLOR_PATTERN);
      if (matches) offenders.push(`${rel}:${index + 1}: ${matches.join(", ")}`);
    });
  }
}

if (offenders.length) {
  console.error("Raw color values found outside tokens.css:");
  for (const line of offenders) console.error("  " + line);
  process.exit(1);
}
console.log("Token check passed: no raw color values in app sources.");
