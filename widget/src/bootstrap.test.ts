import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent } from "@testing-library/react";

import { pickReadableText } from "../../packages/design/src/lib/contrast";
import { WidgetApi } from "./api";
import { initWidget, injectFonts, setAppLoader, type AppModule } from "./bootstrap";
import { normalizeConfig } from "./config";
import { clearSession, loadSession, saveSession } from "./storage";

function mockConfigFetch(config: Record<string, unknown> = {}, status = 200) {
  const mock = vi.fn(async () =>
    new Response(JSON.stringify(status === 200 ? config : { detail: "no" }), {
      status,
      headers: { "Content-Type": "application/json" },
    }),
  );
  vi.stubGlobal("fetch", mock);
  return mock;
}

function defaultMatchMedia() {
  window.matchMedia = vi.fn().mockImplementation((query: string) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    dispatchEvent: vi.fn(),
  }));
}

function scriptTag(dataset: Record<string, string>, src = "https://cdn.example.com/widget/widget.js") {
  const script = document.createElement("script");
  for (const [key, value] of Object.entries(dataset)) script.dataset[key] = value;
  Object.defineProperty(script, "src", { value: src, configurable: true });
  document.body.appendChild(script);
  return script;
}

async function flush() {
  await Promise.resolve();
  await Promise.resolve();
  await Promise.resolve();
}

describe("widget bootstrap", () => {
  beforeEach(() => {
    document.body.innerHTML = "";
    document.head.innerHTML = "";
    localStorage.clear();
    sessionStorage.clear();
    defaultMatchMedia();
  });
  afterEach(() => {
    document.body.innerHTML = "";
    document.head.innerHTML = "";
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("requires data-key, mounts a shadow root and injects font faces into document head", async () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
    const script = scriptTag({});
    expect(initWidget({ script })).toBeNull();
    expect(warn).toHaveBeenCalled();
    mockConfigFetch({});
    const style = injectFonts("https://cdn.example.com/widget/");
    expect(style.parentElement).toBe(document.head);
    expect(style.id).toBe("asc-fonts");
    expect(style.textContent).toContain("https://cdn.example.com/widget/fonts/bricolage-grotesque-latin-wght-normal.woff2");
    expect(style.textContent).toContain("https://cdn.example.com/widget/fonts/instrument-sans-latin-wght-normal.woff2");
    expect(style.textContent).toContain("ASC Anek Bangla");

    const controller = initWidget({ script: scriptTag({ key: "wk_test" }) });
    expect(controller).not.toBeNull();
    expect(controller!.host.shadowRoot).toBe(controller!.shadow);
    expect(controller!.launcher.tagName).toBe("BUTTON");
    expect(controller!.launcher.getAttribute("aria-label")).toBe("Open chat");
    expect(controller!.launcher.style.width === "" || controller!.launcher.dataset.position === "right").toBe(true);
    await flush();
    controller!.destroy();
  });

  it("fetches config, applies brand contrast ink, position, shape and language", async () => {
    mockConfigFetch({
      business: { name: "Demo Shop", logo_url: "" },
      brand_color: "#F0A52B",
      launcher_position: "left",
      launcher_shape: "rounded",
      supported_languages: ["bn"],
      default_language: "bn",
      greeting: { bn: "স্বাগতম", en: "Welcome" },
    });
    const controller = initWidget({ script: scriptTag({ key: "wk_brand" }) });
    await vi.waitFor(() => expect(controller!.getConfig().business.name).toBe("Demo Shop"));
    const wrapper = controller!.shadow.querySelector(".asc-root") as HTMLElement;
    expect(wrapper.style.getPropertyValue("--asc-brand")).toBe("#F0A52B");
    expect(wrapper.style.getPropertyValue("--asc-brand-ink")).toBe(pickReadableText("#F0A52B"));
    expect(controller!.launcher.dataset.position).toBe("left");
    expect(controller!.launcher.dataset.shape).toBe("rounded");
    expect(controller!.launcher.getAttribute("aria-label")).toBe("চ্যাট খুলুন");
    expect(controller!.getConfig().business.name).toBe("Demo Shop");
    controller!.destroy();
  });

  it("lazy-loads the app exactly once on first open and focuses it", async () => {
    mockConfigFetch({});
    const mount = vi.fn();
    const loader = vi.fn(async (): Promise<AppModule> => ({ mount }));
    setAppLoader(loader);
    const controller = initWidget({ script: scriptTag({ key: "wk_open" }) });
    await flush();
    fireEvent.click(controller!.launcher);
    await flush();
    expect(loader).toHaveBeenCalledTimes(1);
    expect(loader).toHaveBeenCalledWith("https://cdn.example.com/widget/app.js");
    expect(mount).toHaveBeenCalledTimes(1);
    const [container, props] = mount.mock.calls[0];
    expect(container).toBeInstanceOf(HTMLElement);
    expect(props.widgetKey).toBe("wk_open");
    expect(controller!.launcher.hidden).toBe(true);
    expect(controller!.launcher.getAttribute("aria-expanded")).toBe("true");
    fireEvent.click(controller!.launcher);
    await flush();
    expect(loader).toHaveBeenCalledTimes(1);
    controller!.destroy();
  });

  it("shows the unread dot when minimized and a new message arrives", async () => {
    mockConfigFetch({});
    let capturedProps: { onUnread: () => void; onMinimize: () => void } | null = null;
    setAppLoader(async () => ({
      mount: (_container, props) => {
        capturedProps = props;
      },
    }));
    const controller = initWidget({ script: scriptTag({ key: "wk_unread" }) });
    await flush();
    fireEvent.click(controller!.launcher);
    await flush();
    const dot = controller!.shadow.querySelector(".asc-unread") as HTMLElement;
    expect(dot.hidden).toBe(true);
    capturedProps!.onMinimize();
    expect(controller!.launcher.hidden).toBe(false);
    expect(controller!.launcher.getAttribute("aria-expanded")).toBe("false");
    capturedProps!.onUnread();
    expect(dot.hidden).toBe(false);
    fireEvent.click(controller!.launcher);
    await flush();
    expect(dot.hidden).toBe(true);
    controller!.destroy();
  });

  it("auto-opens scripted demo mode and shows the greeting bubble once after 6s", async () => {
    vi.useFakeTimers();
    mockConfigFetch({ greeting: { en: "Hello there", bn: "স্বাগতম" } });
    setAppLoader(async () => ({ mount: vi.fn() }));
    const controller = initWidget({ script: scriptTag({ key: "wk_greet" }) });
    await vi.advanceTimersByTimeAsync(0);
    const bubble = controller!.shadow.querySelector(".asc-greeting") as HTMLElement;
    expect(bubble.hidden).toBe(true);
    await vi.advanceTimersByTimeAsync(6000);
    expect(bubble.hidden).toBe(false);
    expect(bubble.textContent).toContain("Hello there");
    expect(sessionStorage.getItem("asc:greeting-shown")).toBe("1");
    const dismiss = document.createElement("span");
    void dismiss;
    controller!.open();
    expect(bubble.hidden).toBe(true);
    controller!.destroy();
    vi.useRealTimers();

    vi.useFakeTimers();
    const second = initWidget({ script: scriptTag({ key: "wk_greet2" }) });
    await vi.advanceTimersByTimeAsync(6500);
    const bubble2 = second!.shadow.querySelector(".asc-greeting") as HTMLElement;
    expect(bubble2.hidden).toBe(true);
    second!.destroy();
    vi.useRealTimers();
  });

  it("skips greeting bubble for reduced motion and skips for demo mode", async () => {
    vi.useFakeTimers();
    window.matchMedia = vi.fn().mockImplementation((query: string) => ({
      matches: query.includes("prefers-reduced-motion"),
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    }));
    mockConfigFetch({});
    setAppLoader(async () => ({ mount: vi.fn() }));
    const controller = initWidget({ script: scriptTag({ key: "wk_reduced" }) });
    await vi.advanceTimersByTimeAsync(6500);
    const bubble = controller!.shadow.querySelector(".asc-greeting") as HTMLElement;
    expect(bubble.hidden).toBe(true);
    controller!.destroy();

    mockConfigFetch({});
    setAppLoader(async () => ({ mount: vi.fn() }));
    const demo = initWidget({ script: scriptTag({ key: "wk_demo", demo: "order-bn" }) });
    await vi.advanceTimersByTimeAsync(6500);
    const demoBubble = demo!.shadow.querySelector(".asc-greeting") as HTMLElement;
    expect(demoBubble.hidden).toBe(true);
    demo!.destroy();
    vi.useRealTimers();
  });
});

describe("widget storage and api", () => {
  beforeEach(() => {
    localStorage.clear();
    defaultMatchMedia();
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("roundtrips sessions and survives storage errors", () => {
    const session = {
      sessionId: "s1",
      sessionToken: "tok",
      messages: [{ id: 1, role: "bot" as const, content: "hi", language: "en" }],
      language: "bn" as const,
    };
    saveSession("wk", session);
    expect(loadSession("wk")).toEqual(session);
    clearSession("wk");
    expect(loadSession("wk")).toBeNull();
    const spy = vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("quota");
    });
    expect(() => saveSession("wk", session)).not.toThrow();
    spy.mockRestore();
  });

  it("attaches widget and session headers and exposes status/detail on errors", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ id: "s1", session_token: "tok", greeting: "hi", language: "en" }), {
          status: 201,
        }),
      )
      .mockResolvedValueOnce(new Response(JSON.stringify({ detail: "Too many requests" }), { status: 429 }))
      .mockRejectedValueOnce(new TypeError("network down"));
    vi.stubGlobal("fetch", fetchMock);
    const api = new WidgetApi("https://api.example.com/", "wk_key");
    const created = await api.createSession("en");
    expect(created.id).toBe("s1");
    const firstInit = fetchMock.mock.calls[0][1] as RequestInit;
    expect((firstInit.headers as Record<string, string>)["X-Widget-Key"]).toBe("wk_key");
    api.setSessionToken("tok123");
    await expect(api.sendMessage("s1", "Hello")).rejects.toMatchObject({
      status: 429,
      detail: "Too many requests",
    });
    const secondInit = fetchMock.mock.calls[1][1] as RequestInit;
    expect((secondInit.headers as Record<string, string>)["X-Session-Token"]).toBe("tok123");
    await expect(api.getConfig()).rejects.toMatchObject({ status: 0, detail: "network_error" });
  });

  it("normalizes incomplete config with safe defaults", () => {
    const config = normalizeConfig({ brand_color: "#123456", poll_interval_seconds: 100 });
    expect(config.business.name).toBe("Support");
    expect(config.supported_languages).toEqual(["en", "bn"]);
    expect(config.poll_interval_seconds).toBe(30);
    expect(config.greeting.en).toContain("How can I help");
    expect(config.quick_replies.bn.length).toBeGreaterThan(0);
  });
});

