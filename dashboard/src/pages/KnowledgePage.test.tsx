import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, apiFetch: vi.fn() };
});

import { apiFetch } from "@/lib/api";
import { renderWithProviders } from "@/test/utils";
import KnowledgePage, { progressStepIndex } from "./KnowledgePage";

const mockApi = vi.mocked(apiFetch);

function setupApi() {
  mockApi.mockImplementation(async (path: string, options?: { method?: string }) => {
    const method = options?.method ?? "GET";
    if (method === "GET" && path === "/api/v1/dashboard/documents/") {
      return { count: 0, next: null, previous: null, results: [] };
    }
    if (method === "GET" && path === "/api/v1/dashboard/faqs/") {
      return { count: 0, next: null, previous: null, results: [] };
    }
    if (method === "POST" && path === "/api/v1/dashboard/documents/") {
      return { id: 7, title: "doc.txt", status: "pending", progress_stage: "uploaded" };
    }
    if (method === "POST" && path === "/api/v1/dashboard/faqs/") {
      return { id: 3 };
    }
    if (method === "POST" && path === "/api/v1/dashboard/test-chat/") {
      const body = (options as { body?: { message: string } }).body;
      return {
        conversation_id: "c1",
        reply: `Reply to ${body?.message}`,
        sources: [
          {
            chunk_id: 1,
            document_title: "Return Policy",
            page: 2,
            passage: "Return policy allows returns within 7 days.",
            score: 0.9,
          },
        ],
        needs_human: false,
      };
    }
    throw new Error(`Unexpected ${method} ${path}`);
  });
}

describe("KnowledgePage", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("asc.businessId", "1");
    mockApi.mockReset();
  });

  it("maps document status and stage to progress steps", () => {
    expect(progressStepIndex("pending", "uploaded")).toBe(0);
    expect(progressStepIndex("processing", "reading")).toBe(1);
    expect(progressStepIndex("processing", "understanding")).toBe(2);
    expect(progressStepIndex("ready", "ready")).toBe(3);
    expect(progressStepIndex("failed", "failed")).toBe(-1);
  });

  it("rejects unsupported extensions and uploads valid files as form data", async () => {
    setupApi();
    const { container } = renderWithProviders(<KnowledgePage />, { route: "/knowledge" });
    const input = container.querySelector("#document-upload") as HTMLInputElement;
    expect(input).toBeTruthy();
    fireEvent.change(input, { target: { files: [new File(["x"], "malware.exe")] } });
    expect(await screen.findByRole("alert")).toHaveTextContent(/not supported/i);
    expect(mockApi).not.toHaveBeenCalledWith(
      "/api/v1/dashboard/documents/",
      expect.objectContaining({ method: "POST" }),
    );

    fireEvent.change(input, { target: { files: [new File(["hello"], "policy.txt")] } });
    await waitFor(() =>
      expect(mockApi).toHaveBeenCalledWith(
        "/api/v1/dashboard/documents/",
        expect.objectContaining({ method: "POST", formData: expect.any(FormData) }),
      ),
    );
  });

  it("tests the bot with conversation history and shows sources", async () => {
    const user = userEvent.setup();
    setupApi();
    const { container } = renderWithProviders(<KnowledgePage />, { route: "/knowledge?tab=test" });
    const input = screen.getByLabelText("Ask the bot a question…");
    await user.type(input, "What is the return policy?");
    await user.click(screen.getByRole("button", { name: "Send" }));
    expect(await screen.findByText("Reply to What is the return policy?")).toBeInTheDocument();
    expect(screen.getByText(/Source: Return Policy/)).toBeInTheDocument();
    expect(container.textContent).toContain("Return policy allows returns within 7 days.");

    await user.type(input, "And delivery?");
    await user.click(screen.getByRole("button", { name: "Send" }));
    await waitFor(() =>
      expect(mockApi).toHaveBeenLastCalledWith(
        "/api/v1/dashboard/test-chat/",
        expect.objectContaining({
          method: "POST",
          body: { message: "And delivery?", conversation_id: "c1" },
        }),
      ),
    );
  });

  it("edits FAQs with a Bangla tab and validates required fields", async () => {
    const user = userEvent.setup();
    setupApi();
    renderWithProviders(<KnowledgePage />, { route: "/knowledge?tab=faqs" });
    await user.click(await screen.findByRole("button", { name: "New FAQ" }));
    await user.click(screen.getByRole("tab", { name: "বাংলা" }));
    expect(screen.getByLabelText("Question (বাংলা)")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Saved" }));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    await user.type(screen.getByLabelText("Question (বাংলা)"), "ডেলিভারি কত দিনে?");
    await user.type(screen.getByLabelText("Answer (বাংলা)"), "সাধারণত ৩ দিন।");
    await user.click(screen.getByRole("button", { name: "Saved" }));
    await waitFor(() =>
      expect(mockApi).toHaveBeenCalledWith(
        "/api/v1/dashboard/faqs/",
        expect.objectContaining({
          method: "POST",
          body: expect.objectContaining({ question_bn: "ডেলিভারি কত দিনে?" }),
        }),
      ),
    );
  });
});
