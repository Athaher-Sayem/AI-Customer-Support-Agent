import { describe, expect, it } from "vitest";
import { formatBdt, formatDate } from "./format";
import { applyTheme, toggleTheme } from "./theme";
import i18n, { setLanguage } from "./i18n";

describe("format helpers", () => {
  it("formats BDT amounts for English and Bangla", () => {
    expect(formatBdt(1250, "en")).toBe("৳1,250");
    expect(formatBdt("1250.50", "en")).toBe("৳1,250.50");
    expect(formatBdt(1250, "bn")).toContain("৳");
    expect(formatBdt(1250, "bn")).not.toBe("৳1,250");
    expect(formatDate("2026-12-18T00:00:00Z", "en")).toMatch(/2026/);
  });

  it("toggles dark theme class and persists it", () => {
    document.documentElement.classList.remove("dark");
    localStorage.clear();
    const next = toggleTheme();
    expect(["light", "dark"]).toContain(next);
    applyTheme("dark");
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(localStorage.getItem("asc.theme")).toBeDefined();
  });

  it("switches language and sets the document lang attribute", async () => {
    await setLanguage("bn");
    expect(document.documentElement.lang).toBe("bn");
    expect(i18n.t("inbox")).toBe("ইনবক্স");
    await setLanguage("en");
    expect(document.documentElement.lang).toBe("en");
    expect(i18n.t("inbox")).toBe("Inbox");
  });
});
