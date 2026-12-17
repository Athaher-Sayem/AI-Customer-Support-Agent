import preset from "../packages/design/tailwind-preset.js";

/** @type {import('tailwindcss').Config} */
export default {
  presets: [preset],
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{ts,tsx}", "../packages/design/src/**/*.{ts,tsx}"],
};
