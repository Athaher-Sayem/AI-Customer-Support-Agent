import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import App from "./App";

function renderApp() {
  return render(<App />);
}

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("landing page", () => {
  beforeEach(() => {
    localStorage.clear();
    document.head.querySelectorAll("script[data-asc-jsonld]").forEach((node) => node.remove());
    vi.restoreAllMocks();
  });
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("switches language for nav and hero and sets html lang", async () => {
    const user = userEvent.setup();
    renderApp();
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(
      "Answer every customer in Bangla and English, day and night.",
    );
    expect(document.documentElement.lang).toBe("en");
    await user.click(screen.getByRole("button", { name: "Switch to Bangla" }));
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(
      "প্রতিটি গ্রাহকের প্রশ্নের উত্তর দিন, বাংলা ও ইংরেজিতে, দিনরাত।",
    );
    expect(screen.getByRole("link", { name: "কীভাবে কাজ করে" })).toBeInTheDocument();
    expect(document.documentElement.lang).toBe("bn");
    expect(localStorage.getItem("asc.lang")).toBe("bn");
  });

  it("renders hero copy exactly in both languages", async () => {
    const user = userEvent.setup();
    renderApp();
    expect(screen.getByText("Answer every customer in Bangla and English, day and night.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Switch to Bangla" }));
    expect(screen.getByText("প্রতিটি গ্রাহকের প্রশ্নের উত্তর দিন, বাংলা ও ইংরেজিতে, দিনরাত।")).toBeInTheDocument();
    expect(screen.getByText(/বট অর্ডার যাচাই করে/)).toBeInTheDocument();
  });

  it("renders three BDT pricing plans with yearly toggle and marks placeholder source", async () => {
    const user = userEvent.setup();
    renderApp();
    expect(screen.getByRole("heading", { name: "Starter" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Growth" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Business" })).toBeInTheDocument();
    expect(screen.getByText("৳1,490")).toBeInTheDocument();
    const yearly = screen.getByRole("button", { name: "Yearly" });
    expect(yearly).toHaveAttribute("aria-pressed", "false");
    await user.click(yearly);
    expect(yearly).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByText("2 months free on yearly billing")).toBeInTheDocument();
    expect(screen.getByText("৳14,900")).toBeInTheDocument();
    const source = readFileSync(resolve(process.cwd(), "src/content/pricing.ts"), "utf8");
    expect(source).toContain("// PLACEHOLDER pricing — replace with real numbers before launch");
  });

  it("toggles FAQ items with aria-expanded and keyboard", async () => {
    const user = userEvent.setup();
    renderApp();
    const first = screen.getByRole("button", { name: "How does the bot answer in Bangla and English?" });
    expect(first).toHaveAttribute("aria-expanded", "true");
    const second = screen.getByRole("button", { name: "Can it look up my real orders?" });
    expect(second).toHaveAttribute("aria-expanded", "false");
    second.focus();
    await user.keyboard("{Enter}");
    expect(second).toHaveAttribute("aria-expanded", "true");
    expect(first).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByText(/verify their order number/)).toBeInTheDocument();
    await user.keyboard(" ");
    expect(second).toHaveAttribute("aria-expanded", "false");
  });

  it("validates lead form in English and Bangla and posts a valid request", async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn(async () => jsonResponse({ id: 7 }, 201));
    vi.stubGlobal("fetch", fetchMock);
    renderApp();
    const submitButtons = screen.getAllByRole("button", { name: "Book a demo" });
    await user.click(submitButtons[submitButtons.length - 1]);
    expect(screen.getByText("Enter your name.")).toBeInTheDocument();
    expect(screen.getByText("Enter a valid Bangladeshi mobile number, like 01712345678.")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();

    await user.type(screen.getByLabelText("Your name"), "Nusrat Jahan");
    await user.type(screen.getByLabelText("Business name"), "Nusrat Fashion");
    await user.type(screen.getByLabelText("Phone number"), "01712345678");
    await user.type(screen.getByLabelText("Email address"), "nusrat@example.com");
    await user.type(screen.getByLabelText(/What would you like to automate/), "Order questions");
    await user.click(submitButtons[submitButtons.length - 1]);
    expect(await screen.findByText(/Thanks! We received your request/)).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringMatching(/\/api\/v1\/public\/leads\/$/),
      expect.objectContaining({ method: "POST" }),
    );
    const body = JSON.parse((fetchMock.mock.calls[0] as unknown as [string, RequestInit])[1].body as string);
    expect(body).toMatchObject({ name: "Nusrat Jahan", phone: "01712345678", language: "en", website: "" });

    await user.click(screen.getByRole("button", { name: "Switch to Bangla" }));
    await user.click(screen.getByRole("button", { name: "ডেমো বুক করুন" }));
    expect(await screen.findByText("আপনার নাম লিখুন।")).toBeInTheDocument();
  });

  it("shows rate-limit and network errors with retry on the lead form", async () => {
    const user = userEvent.setup();
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ detail: "slow down" }, 429))
      .mockResolvedValueOnce(jsonResponse({ id: 1 }, 201));
    vi.stubGlobal("fetch", fetchMock);
    renderApp();
    await user.type(screen.getByLabelText("Your name"), "Rahim");
    await user.type(screen.getByLabelText("Business name"), "Rahim Store");
    await user.type(screen.getByLabelText("Phone number"), "01712345678");
    await user.type(screen.getByLabelText("Email address"), "rahim@example.com");
    await user.click(screen.getByRole("button", { name: "Book a demo" }));
    const alerts = await screen.findAllByRole("alert");
    expect(alerts.some((node) => node.textContent?.includes("Too many requests"))).toBe(true);
    await user.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByText(/Thanks! We received your request/)).toBeInTheDocument();

    cleanup();
    vi.stubGlobal("fetch", vi.fn().mockRejectedValueOnce(new TypeError("offline")));
    renderApp();
    await user.type(screen.getByLabelText("Your name"), "Rahim");
    await user.type(screen.getByLabelText("Business name"), "Rahim Store");
    await user.type(screen.getByLabelText("Phone number"), "01712345678");
    await user.type(screen.getByLabelText("Email address"), "rahim@example.com");
    await user.click(screen.getByRole("button", { name: "Book a demo" }));
    expect(await screen.findByText(/We couldn't send your request/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
  });

  it("sets SEO title, canonical, hreflang, OG image and JSON-LD on language change", async () => {
    const user = userEvent.setup();
    renderApp();
    expect(document.title).toBe("AI Customer Support Agent — Answer every customer in Bangla and English");
    expect(document.head.querySelector('link[rel="canonical"]')?.getAttribute("href")).toMatch(/\/$/);
    expect(document.head.querySelector('link[hreflang="en"]')?.getAttribute("href")).toMatch(/\/$/);
    expect(document.head.querySelector('link[hreflang="bn"]')?.getAttribute("href")).toMatch(/\?lang=bn$/);
    expect(document.head.querySelector('link[hreflang="x-default"]')?.getAttribute("href")).toMatch(/\/$/);
    expect(document.head.querySelector('meta[property="og:image"]')?.getAttribute("content")).toMatch(/\/og-image\.png$/);
    const jsonLd = JSON.parse(document.head.querySelector('script[data-asc-jsonld="true"]')?.textContent || "{}");
    expect(jsonLd["@graph"].map((item: { "@type": string }) => item["@type"])).toEqual([
      "SoftwareApplication",
      "FAQPage",
    ]);
    await user.click(screen.getByRole("button", { name: "Switch to Bangla" }));
    await waitFor(() => expect(document.title).toContain("এআই কাস্টমার সাপোর্ট এজেন্ট"));
    expect(document.head.querySelector('link[rel="canonical"]')?.getAttribute("href")).toMatch(/\?lang=bn$/);
  });

  it("has a single h1 and semantic landmarks", () => {
    renderApp();
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    expect(screen.getByRole("banner")).toBeInTheDocument();
    expect(screen.getByRole("main")).toBeInTheDocument();
    expect(screen.getByRole("contentinfo")).toBeInTheDocument();
  });

  it("ships robots.txt and sitemap.xml listing both locales", () => {
    const robots = readFileSync(resolve(process.cwd(), "public/robots.txt"), "utf8");
    const sitemap = readFileSync(resolve(process.cwd(), "public/sitemap.xml"), "utf8");
    expect(robots).toContain("Allow: /");
    expect(robots).toContain("Sitemap:");
    expect(sitemap).toContain("?lang=bn");
    expect(sitemap).toContain('hreflang="bn"');
    expect(sitemap).toContain('hreflang="en"');
    expect(sitemap).toContain('hreflang="x-default"');
  });
});

