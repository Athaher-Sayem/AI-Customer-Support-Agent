export type ThemePreference = "light" | "dark" | "system";

const STORAGE_KEY = "asc.theme";

export function getStoredTheme(): ThemePreference {
  const stored = localStorage.getItem(STORAGE_KEY);
  return stored === "light" || stored === "dark" || stored === "system" ? stored : "system";
}

export function resolveTheme(preference: ThemePreference): "light" | "dark" {
  if (preference !== "system") return preference;
  if (typeof window !== "undefined" && window.matchMedia) {
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }
  return "light";
}

export function applyTheme(preference: ThemePreference) {
  const resolved = resolveTheme(preference);
  document.documentElement.classList.toggle("dark", resolved === "dark");
  document.documentElement.dataset.theme = resolved;
  return resolved;
}

export function setThemePreference(preference: ThemePreference) {
  localStorage.setItem(STORAGE_KEY, preference);
  return applyTheme(preference);
}

export function initTheme() {
  applyTheme(getStoredTheme());
}

export function toggleTheme() {
  const current = getStoredTheme();
  const resolved = resolveTheme(current);
  const next: ThemePreference = resolved === "dark" ? "light" : "dark";
  return setThemePreference(next);
}
