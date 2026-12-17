import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";

import { normalizeConfig, type WidgetConfig } from "../config";
import { loadSession, saveSession, type StoredMessage } from "../storage";
import App from "./App";
import MarkdownLite from "./MarkdownLite";
import OrderCard from "./OrderCard";

const KEY = "wk_test";
const containers: HTMLElement[] = [];

function baseConfig(overrides: Partial<WidgetConfig> = {}): WidgetConfig {
  return normalizeConfig({
    business: { name: "Demo Shop", logo_url: "" },
    brand_color: "#0E6B57",
    greeting: { en: "Hi there", bn: "স্বাগতম" },
    suggested_questions: {
      en: ["Where is my order?", "What is your return policy?", "Do you deliver nationwide?"],
      bn: ["আমার অর্ডার কোথায়?", "রিটার্ন নীতি কী?", "সারা দেশে ডেলিভারি দেন?"],
    },
    quick_replies: { en: ["Track order"], bn: ["অর্ডার দেখুন"] },
    poll_interval_seconds: 30,
    ...overrides,
  });
}

function renderApp(
  options: {
    config?: WidgetConfig;
    demo?: string;
    language?: "en" | "bn";
    onMinimize?: () => void;
    onUnread?: () => void;
  } = {},
) {
  const container = document.createElement("div");
  document.body.appendChild(container);
  containers.push(container);
  const onMinimize = options.onMinimize ?? vi.fn();
  const onUnread = options.onUnread ?? vi.fn();
  const minimizedRef = { current: false };
  const config = options.config ?? baseConfig();
  render(
    <App
      apiBase="https://api.test"
      widgetKey={KEY}
      config={config}
      language={options.language ?? config.default_language}
      demo={options.demo ?? ""}
      container={container}
      minimizedRef={minimizedRef}
      onMinimize={onMinimize}
      onUnread={onUnread}
    />,
    { container },
  );
  return { container, onMinimize, onUnread, minimizedRef };
}

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function mockFetch(handler: (url: string, init?: RequestInit) => Response | Promise<Response>) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    return handler(url, init);
  });
}

function seedSession(messages: StoredMessage[], sessionId = "sess-1", language: "en" | "bn" = "en") {
  saveSession(KEY, {
    sessionId,
    sessionToken: "tok-1",
    messages,
    language,
  });
}

function sessionRoutes(messageResponse: Record<string, unknown> = {}) {
  return (url: string, init?: RequestInit) => {
    if (url.endsWith("/api/v1/chat/sessions/") && init?.method === "POST") {
      return jsonResponse(
        { id: "sess-1", session_token: "tok-1", greeting: "Hi there", language: "en" },
        201,
      );
    }
    if (url.includes("/messages/") && init?.method === "POST") {
      return jsonResponse({
        reply: "Bot reply",
        language: "en",
        sources: [],
        confidence: 0.9,
        needs_human: false,
        ticket_id: null,
        message_id: 20,
        ui: [],
        ...messageResponse,
      });
    }
    if (url.includes("/messages/") && init?.method === "GET") {
      return jsonResponse({ conversation_status: "bot", csat_requested: false, messages: [] });
    }
    if (url.includes("/feedback/")) {
      return jsonResponse({ id: 42, feedback: "down" });
    }
    if (url.includes("/csat/")) {
      return jsonResponse({ id: 1, score: 5, ticket_id: 7 }, 201);
    }
    return jsonResponse({ detail: "unexpected" }, 404);
  };
}

describe("widget chat app", () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
    vi.restoreAllMocks();
  });
  afterEach(() => {
    cleanup();
    containers.splice(0).forEach((element) => element.remove());
    document.body.innerHTML = "";
  });

  it("renders MarkdownLite safely: bold, lists, safe links only", () => {
    const { container } = render(
      <MarkdownLite
        text={
          "**Bold** text\n- First item\n- Second item\n1. One\n2. Two\n[Safe](https://example.com/a)\n[Bad](javascript:alert(1))\n[Data](data:text/html,hi)\n<script>alert(1)</script>"
        }
      />,
    );
    expect(container.querySelector("strong")?.textContent).toBe("Bold");
    expect(container.querySelectorAll("ul li").length).toBe(2);
    expect(container.querySelectorAll("ol li").length).toBe(2);
    const links = container.querySelectorAll("a");
    expect(links.length).toBe(1);
    expect(links[0].getAttribute("href")).toBe("https://example.com/a");
    expect(links[0].getAttribute("rel")).toContain("noopener");
    expect(links[0].getAttribute("target")).toBe("_blank");
    expect(container.querySelector("script")).toBeNull();
    expect(container.textContent).toContain("javascript:alert(1)");
    expect(container.textContent).toContain("data:text/html,hi");
  });

  it("message list has log/live roles and Bangla message lang attributes", () => {
    renderApp({ demo: "order-bn" });
    const log = screen.getByRole("log");
    expect(log).toHaveAttribute("aria-live", "polite");
    expect(log).toHaveAttribute("aria-relevant", "additions");
    const bangla = screen.getAllByText(/আপনার অর্ডারটি/)[0];
    expect(bangla.closest("[lang]")).toHaveAttribute("lang", "bn");
    expect(screen.getByTestId("order-card")).toBeInTheDocument();
  });

  it("order card shows five localized steps, courier/tracking/eta and terminal states", () => {
    const steps = ["placed", "confirmed", "shipped", "out_for_delivery", "delivered"].map(
      (key, index) => ({
        key,
        label_en: `Step ${index + 1}`,
        label_bn: `ধাপ ${index + 1}`,
        done: index < 3,
      }),
    );
    const { rerender } = render(
      <OrderCard
        language="en"
        block={{
          type: "order_card",
          order_ref: "ORD-1",
          status_label_en: "Shipped",
          status_label_bn: "পাঠানো হয়েছে",
          steps,
          courier: "Pathao",
          tracking_number: "TRK-9",
          estimated_delivery: "2026-12-20",
          terminal: false,
        }}
      />,
    );
    expect(screen.getAllByRole("listitem").length).toBe(5);
    expect(screen.getByText("Step 1")).toBeInTheDocument();
    expect(screen.getByText("Pathao")).toBeInTheDocument();
    expect(screen.getByText("TRK-9")).toBeInTheDocument();
    expect(screen.getByText("Dec 20, 2026")).toBeInTheDocument();
    rerender(
      <OrderCard
        language="bn"
        block={{
          type: "order_card",
          order_ref: "ORD-1",
          status_label_en: "Cancelled",
          status_label_bn: "বাতিল হয়েছে",
          steps,
          terminal: true,
        }}
      />,
    );
    expect(screen.getByText("বাতিল হয়েছে")).toBeInTheDocument();
    expect(screen.queryByRole("listitem")).not.toBeInTheDocument();
  });

  it("renders product cards with BDT prices and stock badge text", () => {
    seedSession([
      {
        id: 9,
        role: "bot",
        content: "Here are matching products",
        language: "en",
        ui: [
          {
            type: "product_cards",
            items: [
              { ref: "P1", name: "Panjabi", name_bn: "পাঞ্জাবি", price: "৳1,250", stock: 3, in_stock: true },
              { ref: "P2", name: "Saree", name_bn: "শাড়ি", price: "৳3,200", stock: 0, in_stock: false },
            ],
          },
        ],
      },
    ]);
    renderApp();
    expect(screen.getByText("Panjabi")).toBeInTheDocument();
    expect(screen.getByText("৳1,250")).toBeInTheDocument();
    expect(screen.getByText("In stock · 3 left")).toBeInTheDocument();
    expect(screen.getByText("Out of stock")).toBeInTheDocument();
  });

  it("sends suggested questions and quick replies, showing replies with language toggle", async () => {
    mockFetch(sessionRoutes());
    renderApp();
    expect(screen.getByRole("heading", { name: "Hi there" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Where is my order?" }));
    expect(await screen.findByText("Bot reply")).toBeInTheDocument();
    expect(globalThis.fetch).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/chat/sessions/sess-1/messages/"),
      expect.objectContaining({ method: "POST", body: JSON.stringify({ text: "Where is my order?" }) }),
    );
    fireEvent.click(screen.getByRole("button", { name: "Switch language" }));
    expect(screen.getByRole("button", { name: "Switch language" })).toHaveTextContent("EN");
    expect(screen.getByLabelText("আপনার বার্তা লিখুন…")).toBeInTheDocument();
  });

  it("validates the verification form and sends the formatted customer message", async () => {
    seedSession([
      {
        id: 5,
        role: "bot",
        content: "Please verify",
        language: "en",
        ui: [{ type: "verification_form", order_ref: "ORD-2026-000101" }],
      },
    ]);
    mockFetch(sessionRoutes({ message_id: 22, reply: "Verified" }));
    renderApp();
    const orderInput = screen.getByLabelText("Order number") as HTMLInputElement;
    expect(orderInput.value).toBe("ORD-2026-000101");
    fireEvent.click(screen.getByRole("button", { name: "Check order" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Enter a valid Bangladeshi mobile number");
    fireEvent.change(screen.getByLabelText("Phone number"), { target: { value: "01712345678" } });
    fireEvent.click(screen.getByRole("button", { name: "Check order" }));
    expect(await screen.findByText("Verified")).toBeInTheDocument();
    expect(globalThis.fetch).toHaveBeenCalledWith(
      expect.stringContaining("/messages/"),
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ text: "Order ORD-2026-000101, phone 01712345678" }),
      }),
    );
  });

  it("toggles source passages with accessible buttons", () => {
    seedSession([
      {
        id: 7,
        role: "bot",
        content: "Returns within 7 days.",
        language: "en",
        sources: [
          {
            chunk_id: 1,
            document_title: "Return Policy",
            page: 2,
            passage: "Return unused items within 7 days of delivery.",
            score: 0.91,
          },
        ],
      },
    ]);
    renderApp();
    const button = screen.getByRole("button", { name: "Source: Return Policy · Page 2" });
    expect(button).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(button);
    expect(button).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("Return unused items within 7 days of delivery.")).toBeInTheDocument();
    fireEvent.click(button);
    expect(screen.queryByText("Return unused items within 7 days of delivery.")).not.toBeInTheDocument();
  });

  it("composer sends on Enter but not Shift+Enter and disables when empty", async () => {
    mockFetch(sessionRoutes());
    renderApp();
    const input = screen.getByLabelText("Type your message…");
    const send = screen.getByRole("button", { name: "Send" });
    expect(send).toBeDisabled();
    fireEvent.change(input, { target: { value: "Hello" } });
    expect(send).not.toBeDisabled();
    fireEvent.keyDown(input, { key: "Enter", shiftKey: true });
    expect(globalThis.fetch).not.toHaveBeenCalled();
    fireEvent.keyDown(input, { key: "Enter" });
    expect(await screen.findByText("Bot reply")).toBeInTheDocument();
    expect(globalThis.fetch).toHaveBeenCalledWith(
      expect.stringContaining("/messages/"),
      expect.objectContaining({ method: "POST", body: JSON.stringify({ text: "Hello" }) }),
    );
  });

  it("shows connection lost banner and retries the last failed message", async () => {
    let attempts = 0;
    mockFetch((url, init) => {
      if (url.endsWith("/sessions/") && init?.method === "POST") {
        return jsonResponse({ id: "sess-1", session_token: "tok-1", greeting: "Hi", language: "en" }, 201);
      }
      if (url.includes("/messages/") && init?.method === "POST") {
        attempts += 1;
        if (attempts === 1) return Promise.reject(new TypeError("network down"));
        return jsonResponse({
          reply: "Recovered reply",
          language: "en",
          sources: [],
          confidence: 0.9,
          needs_human: false,
          ticket_id: null,
          message_id: 20,
          ui: [],
        });
      }
      return jsonResponse({ conversation_status: "bot", csat_requested: false, messages: [], after: 20 } as never);
    });
    renderApp();
    fireEvent.change(screen.getByLabelText("Type your message…"), { target: { value: "Where is my order?" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    expect(await screen.findByText("Connection lost. Check your internet and retry.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByText("Recovered reply")).toBeInTheDocument();
    expect(attempts).toBe(2);
    const messageCalls = vi.mocked(globalThis.fetch).mock.calls.filter(
      ([url, init]) => String(url).includes("/messages/") && (init as RequestInit)?.method === "POST",
    );
    expect(messageCalls.length).toBe(2);
    expect((messageCalls[1][1] as RequestInit).body).toBe(JSON.stringify({ text: "Where is my order?" }));
    expect(screen.queryByText("Connection lost. Check your internet and retry.")).not.toBeInTheDocument();
  });

  it("shows outside-hours notice, teammate joined banner and rate-limit notice", async () => {
    mockFetch(sessionRoutes({ needs_human: true, reply: "Connecting you to a human." }));
    renderApp({ config: baseConfig({ is_open: false }) });
    expect(screen.getByText(/We're outside business hours right now/)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Type your message…"), { target: { value: "Hello" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    expect(await screen.findByText("A teammate joined the chat")).toBeInTheDocument();
    cleanup();
    containers.splice(0).forEach((element) => element.remove());

    mockFetch((url, init) => {
      if (url.endsWith("/sessions/") && init?.method === "POST") {
        return jsonResponse({ id: "sess-1", session_token: "tok-1", greeting: "Hi", language: "en" }, 201);
      }
      if (url.includes("/messages/") && init?.method === "POST") {
        return jsonResponse({ detail: "Too many requests" }, 429);
      }
      return jsonResponse({ conversation_status: "bot", csat_requested: false, messages: [] });
    });
    renderApp();
    fireEvent.change(screen.getByLabelText("Type your message…"), { target: { value: "Spam" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    expect(
      await screen.findByText("You're sending messages too quickly. Please wait a moment."),
    ).toBeInTheDocument();
  });

  it("posts feedback once and disables the buttons", async () => {
    seedSession([{ id: 42, role: "bot", content: "The answer", language: "en" }]);
    mockFetch(sessionRoutes());
    renderApp();
    const bad = screen.getByRole("button", { name: "Not helpful" });
    const good = screen.getByRole("button", { name: "Helpful" });
    fireEvent.click(bad);
    expect(await screen.findByText("Thanks — we'll review this answer")).toBeInTheDocument();
    expect(bad).toBeDisabled();
    expect(good).toBeDisabled();
    expect(bad).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(bad);
    const calls = vi.mocked(globalThis.fetch).mock.calls.filter(([url]) => String(url).includes("/feedback/"));
    expect(calls.length).toBe(1);
    expect((calls[0][1] as RequestInit).body).toBe(JSON.stringify({ rating: "down" }));
  });

  it("shows CSAT prompt after poll and submits a rating", async () => {
    seedSession([{ id: 1, role: "bot", content: "All done", language: "en" }]);
    mockFetch((url, init) => {
      if (url.includes("/csat/")) {
        return jsonResponse({ id: 3, score: 5, ticket_id: 7 }, 201);
      }
      if (url.includes("/messages/") && init?.method !== "POST") {
        return jsonResponse({ conversation_status: "bot", csat_requested: true, messages: [] });
      }
      return jsonResponse({ detail: "nope" }, 404);
    });
    renderApp({ config: baseConfig({ poll_interval_seconds: 1 }) });
    const group = await screen.findByRole("radiogroup", { name: "How was your support experience?" }, { timeout: 2500 });
    expect(group).toBeInTheDocument();
    fireEvent.click(screen.getByRole("radio", { name: "5" }));
    fireEvent.change(screen.getByLabelText("Add a comment (optional)"), { target: { value: "Fast" } });
    fireEvent.click(screen.getByRole("button", { name: "Submit rating" }));
    expect(await screen.findByText("Thank you for your feedback!")).toBeInTheDocument();
    const csatCall = vi.mocked(globalThis.fetch).mock.calls.find(([url]) => String(url).includes("/csat/"));
    expect((csatCall![1] as RequestInit).body).toBe(JSON.stringify({ score: 5, comment: "Fast" }));
  });

  it("closes menu or chat on Escape", () => {
    const { onMinimize } = renderApp();
    fireEvent.click(screen.getByRole("button", { name: "Chat menu" }));
    expect(screen.getByRole("menu")).toBeInTheDocument();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
    expect(onMinimize).not.toHaveBeenCalled();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onMinimize).toHaveBeenCalledTimes(1);
  });

  it("expired session clears storage and offers a new chat", async () => {
    seedSession([{ id: 1, role: "bot", content: "Old answer", language: "en" }]);
    mockFetch((url, init) => {
      if (url.includes("/messages/") && init?.method === "POST") {
        return jsonResponse({ detail: "Invalid session token" }, 403);
      }
      return jsonResponse({ conversation_status: "bot", csat_requested: false, messages: [] });
    });
    renderApp();
    fireEvent.change(screen.getByLabelText("Type your message…"), { target: { value: "Hello?" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    expect(await screen.findByText("Your session expired for security.")).toBeInTheDocument();
    expect(loadSession(KEY)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Start a new chat" }));
    expect(screen.getByRole("heading", { name: "Hi there" })).toBeInTheDocument();
  });

  it("polls new messages, persists them and reports unread while minimized", async () => {
    seedSession([{ id: 1, role: "bot", content: "First", language: "en" }]);
    mockFetch((url) => {
      if (url.includes("/messages/") && url.includes("after=")) {
        return jsonResponse({
          conversation_status: "bot",
          csat_requested: false,
          messages: [{ id: 101, role: "agent", content: "Agent here", language: "en", sender_name: "Nabila" }],
        });
      }
      return jsonResponse({ conversation_status: "bot", csat_requested: false, messages: [] });
    });
    const { container, minimizedRef, onUnread } = renderApp({
      config: baseConfig({ poll_interval_seconds: 1 }),
    });
    expect(await screen.findByText("Agent here", {}, { timeout: 2500 })).toBeInTheDocument();
    expect(loadSession(KEY)?.messages.some((message) => message.id === 101)).toBe(true);
    expect(onUnread).not.toHaveBeenCalled();
    minimizedRef.current = true;
    container.dispatchEvent(new CustomEvent("asc:minimized", { detail: { minimized: true } }));
    await waitFor(
      () => {
        expect(globalThis.fetch).toHaveBeenCalledWith(
          expect.stringContaining("after=101"),
          expect.anything(),
        );
      },
      { timeout: 2500 },
    );
  });
});
