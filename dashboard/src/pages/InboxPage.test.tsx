import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, apiFetch: vi.fn() };
});

import { apiFetch } from "@/lib/api";
import { renderWithProviders } from "@/test/utils";
import InboxPage from "./InboxPage";

const mockApi = vi.mocked(apiFetch);

const ticket1 = {
  id: 1,
  reason: "unanswerable",
  priority: "normal",
  status: "open",
  assignee: null,
  conversation: { id: "conv-1", status: "waiting_human", language: "en" },
  last_customer_message: "What is the return policy?",
  created_at: "2026-12-18T10:00:00Z",
  updated_at: "2026-12-18T10:00:00Z",
  resolved_at: null,
};
const ticket2 = {
  ...ticket1,
  id: 2,
  last_customer_message: "আপনাদের ডেলিভারি চার্জ কত?",
  priority: "high",
};
const detail1 = {
  ...ticket1,
  messages: [],
  conversation_messages: [
    {
      id: 11,
      role: "customer",
      content: "What is the return policy?",
      language: "en",
      created_at: "2026-12-18T10:00:00Z",
      sources: [],
      confidence: null,
      needs_human: false,
      ui: [],
      feedback: "",
      sender_name: "",
    },
    {
      id: 12,
      role: "bot",
      content: "You can return within 7 days.",
      language: "en",
      created_at: "2026-12-18T10:00:05Z",
      sources: [
        {
          chunk_id: 1,
          document_title: "Return Policy",
          page: 2,
          passage: "Return policy allows returns within 7 days.",
          score: 0.9,
        },
      ],
      confidence: 0.92,
      needs_human: false,
      ui: [],
      feedback: "",
      sender_name: "",
    },
  ],
};
const detail2 = {
  ...ticket2,
  messages: [],
  conversation_messages: [
    {
      id: 21,
      role: "bot",
      content: "I don't know the delivery charge.",
      language: "en",
      created_at: "2026-12-18T10:01:00Z",
      sources: [],
      confidence: 0.2,
      needs_human: true,
      ui: [],
      feedback: "",
      sender_name: "",
    },
  ],
};

function setupApi(empty = false) {
  mockApi.mockImplementation(async (path: string, options?: { method?: string }) => {
    const method = options?.method ?? "GET";
    if (method === "POST" && path.endsWith("/resolve/")) return { ...ticket1, status: "resolved" };
    if (method === "POST" && path.endsWith("/messages/")) return { id: 99, body: "hi" };
    if (method === "POST" && path === "/api/v1/dashboard/faqs/") return { id: 5 };
    if (path === "/api/v1/dashboard/tickets/1/") return detail1;
    if (path === "/api/v1/dashboard/tickets/2/") return detail2;
    if (path.startsWith("/api/v1/dashboard/tickets/")) {
      const results = empty ? [] : [ticket1, ticket2];
      return { count: results.length, next: null, previous: null, results };
    }
    throw new Error(`Unexpected ${method} ${path}`);
  });
}

describe("InboxPage", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("asc.businessId", "1");
    mockApi.mockReset();
  });

  it("shows provenance, fixes the FAQ, resolves and supports shortcuts", async () => {
    const user = userEvent.setup();
    setupApi();
    renderWithProviders(<InboxPage />);
    expect(await screen.findByRole("heading", { name: "Inbox" })).toBeInTheDocument();
    const botButton = await screen.findByRole("button", {
      name: /You can return within 7 days\./,
    });
    await user.click(botButton);
    expect(screen.getByText("Return Policy")).toBeInTheDocument();
    expect(screen.getByText("Page 2")).toBeInTheDocument();
    expect(screen.getByText("Return policy allows returns within 7 days.")).toBeInTheDocument();
    expect(screen.getByText(/92%/)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Wrong answer\? Fix it/i }));
    const dialog = await screen.findByRole("dialog", { name: /Fix this answer in the FAQ/i });
    expect(dialog).toBeInTheDocument();
    expect(screen.getByLabelText("Question (English)")).toHaveValue("What is the return policy?");
    await user.type(screen.getByLabelText("Answer (English)"), "Returns are allowed within 7 days.");
    await user.click(screen.getByRole("button", { name: "Publish" }));
    await waitFor(() =>
      expect(mockApi).toHaveBeenCalledWith(
        "/api/v1/dashboard/faqs/",
        expect.objectContaining({
          method: "POST",
          body: expect.objectContaining({ answer_en: "Returns are allowed within 7 days." }),
        }),
      ),
    );

    await user.click(screen.getByRole("button", { name: "Resolve" }));
    const confirm = await screen.findByRole("dialog", { name: /Resolve this ticket\?/i });
    expect(confirm).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Confirm" }));
    await waitFor(() =>
      expect(mockApi).toHaveBeenCalledWith(
        "/api/v1/dashboard/tickets/1/resolve/",
        expect.objectContaining({ method: "POST" }),
      ),
    );

    fireEvent.keyDown(window, { key: "j" });
    await waitFor(() =>
      expect(mockApi).toHaveBeenCalledWith(
        "/api/v1/dashboard/tickets/2/",
        expect.objectContaining({ businessId: 1 }),
      ),
    );
    fireEvent.keyDown(window, { key: "/" });
    expect(screen.getByLabelText(/Search tickets/i)).toHaveFocus();
    (document.activeElement as HTMLElement | null)?.blur();
    fireEvent.keyDown(window, { key: "?" });
    expect(await screen.findByRole("dialog", { name: "Keyboard shortcuts" })).toBeInTheDocument();
  });

  it("shows the provenance empty message for order data answers", async () => {
    const user = userEvent.setup();
    setupApi();
    renderWithProviders(<InboxPage />);
    const secondTicket = await screen.findByText("আপনাদের ডেলিভারি চার্জ কত?");
    await user.click(secondTicket);
    const bot = await screen.findByRole("button", { name: /I don't know the delivery charge\./ });
    await user.click(bot);
    expect(
      screen.getByText(/No document source — answered from order data or escalated\./),
    ).toBeInTheDocument();
  });

  it("shows an empty state and an error state with retry", async () => {
    setupApi(true);
    const { unmount } = renderWithProviders(<InboxPage />);
    expect(await screen.findByText("No tickets yet")).toBeInTheDocument();
    unmount();

    mockApi.mockRejectedValue(new Error("network"));
    renderWithProviders(<InboxPage />);
    expect(await screen.findByText(/We couldn't load this data\./)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Retry/i })).toBeInTheDocument();
  });
});
