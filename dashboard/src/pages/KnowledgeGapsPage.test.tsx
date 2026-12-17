import { beforeEach, describe, expect, it, vi } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, apiFetch: vi.fn() };
});

import { apiFetch } from "@/lib/api";
import { renderWithProviders } from "@/test/utils";
import KnowledgeGapsPage from "./KnowledgeGapsPage";

const mockApi = vi.mocked(apiFetch);

const gap = {
  id: 5,
  question: "Do you deliver nationwide?",
  language: "en",
  count: 4,
  variants: ["Can you ship nationwide?", "Sylhet e delivery hoy?"],
  first_seen: "2026-12-10T10:00:00Z",
  last_seen: "2026-12-18T10:00:00Z",
  status: "open",
  resolved_faq_id: null,
};

function setupApi() {
  mockApi.mockImplementation(async (path: string, options?: { method?: string }) => {
    const method = options?.method ?? "GET";
    if (method === "GET" && path.startsWith("/api/v1/dashboard/knowledge-gaps/")) {
      return { count: 1, next: null, previous: null, results: [gap] };
    }
    if (method === "POST" && path.endsWith("/preview/")) {
      return { bn: "হ্যাঁ, সারা দেশে ডেলিভারি দিই।", en: "Yes, we deliver nationwide." };
    }
    if (method === "POST" && path.endsWith("/promote/")) {
      return { faq: { id: 1 }, unanswered: { ...gap, status: "answered" } };
    }
    throw new Error(`Unexpected ${method} ${path}`);
  });
}

describe("KnowledgeGapsPage", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("asc.businessId", "1");
    mockApi.mockReset();
  });

  it("lists ranked gaps and shows variants", async () => {
    setupApi();
    renderWithProviders(<KnowledgeGapsPage />);
    expect(await screen.findByText("Do you deliver nationwide?")).toBeInTheDocument();
    expect(screen.getByText("×4")).toBeInTheDocument();
    expect(screen.getByText(/2 other wordings/)).toBeInTheDocument();
  });

  it("opens the answer drawer, previews both languages and publishes", async () => {
    const user = userEvent.setup();
    setupApi();
    renderWithProviders(<KnowledgeGapsPage />);
    await user.click(await screen.findByRole("button", { name: "Answer it" }));
    const drawer = await screen.findByRole("dialog", { name: "Answer it" });
    expect(drawer).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Publish to knowledge base" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/Answer/);

    await user.type(screen.getByLabelText("Answer (English)"), "Yes, we deliver nationwide.");
    await waitFor(
      () => expect(screen.getByTestId("preview-en")).toHaveTextContent("Yes, we deliver nationwide."),
      { timeout: 1500 },
    );
    await waitFor(() => expect(screen.getByTestId("preview-bn")).toHaveTextContent("হ্যাঁ"), {
      timeout: 1500,
    });
    expect(mockApi).toHaveBeenCalledWith(
      "/api/v1/dashboard/knowledge-gaps/5/preview/",
      expect.objectContaining({ method: "POST" }),
    );

    await user.click(screen.getByRole("button", { name: "Publish to knowledge base" }));
    await waitFor(() =>
      expect(mockApi).toHaveBeenCalledWith(
        "/api/v1/dashboard/knowledge-gaps/5/promote/",
        expect.objectContaining({
          method: "POST",
          body: { answer_en: "Yes, we deliver nationwide.", answer_bn: "" },
        }),
      ),
    );
    await waitFor(() => expect(screen.queryByRole("dialog", { name: "Answer it" })).not.toBeInTheDocument());
  });
});
