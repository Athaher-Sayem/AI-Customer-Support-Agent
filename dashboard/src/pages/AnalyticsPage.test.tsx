import { beforeEach, describe, expect, it, vi } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, apiFetch: vi.fn() };
});

import { apiFetch } from "@/lib/api";
import { renderWithProviders } from "@/test/utils";
import AnalyticsPage from "./AnalyticsPage";

const mockApi = vi.mocked(apiFetch);

const sample = {
  range_days: 7,
  kpis: {
    total_conversations: 5,
    bot_resolved_rate: 0.6,
    escalated_conversations: 2,
    open_tickets: 1,
    open_gaps: 3,
    avg_confidence: 0.82,
  },
  conversations_per_day: [
    { date: "2026-12-17", count: 2 },
    { date: "2026-12-18", count: 3 },
  ],
  top_gaps: [
    { id: 1, question: "Do you deliver nationwide?", count: 4 },
    { id: 2, question: "Can I pay with bKash?", count: 2 },
  ],
};

describe("AnalyticsPage", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("asc.businessId", "1");
    mockApi.mockReset();
  });

  it("renders an emphasized bot-resolution tile and accessible chart tables", async () => {
    mockApi.mockResolvedValue(sample);
    renderWithProviders(<AnalyticsPage />);
    expect(await screen.findByText("60%")).toBeInTheDocument();
    const tile = screen.getByTestId("kpi-bot-resolution");
    expect(tile.className).toContain("md:col-span-2");
    expect(screen.getByText("60%").className).toContain("text-4xl");
    expect(screen.getByRole("img", { name: "Conversations per day" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Top knowledge gaps" })).toBeInTheDocument();
    expect(screen.getByRole("table", { name: "Conversations per day" })).toBeInTheDocument();
    expect(screen.getByRole("table", { name: "Top knowledge gaps" })).toBeInTheDocument();
    expect(screen.getByText("82%")).toBeInTheDocument();
  });

  it("refetches when the range changes", async () => {
    const user = userEvent.setup();
    mockApi.mockResolvedValue(sample);
    renderWithProviders(<AnalyticsPage />);
    await screen.findByText("60%");
    await user.click(screen.getByRole("button", { name: "30 days" }));
    await waitFor(() =>
      expect(mockApi).toHaveBeenCalledWith(
        "/api/v1/dashboard/analytics/overview/?range=30d",
        expect.objectContaining({ businessId: 1 }),
      ),
    );
  });

  it("shows an empty state with a test-bot action and an error state with retry", async () => {
    mockApi.mockResolvedValue({ ...sample, kpis: { ...sample.kpis, total_conversations: 0 }, top_gaps: [] });
    const { unmount } = renderWithProviders(<AnalyticsPage />);
    expect(await screen.findByText("No conversations in this range")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Ask a test question" })).toBeInTheDocument();
    unmount();

    mockApi.mockRejectedValue(new Error("boom"));
    renderWithProviders(<AnalyticsPage />);
    expect(await screen.findByText(/We couldn't load this data\./)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
  });
});
