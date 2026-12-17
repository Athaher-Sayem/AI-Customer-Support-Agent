import { beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import "@/lib/i18n";

const logoutMock = vi.fn();
const switchBusinessMock = vi.fn();
const businessState = {
  businesses: [
    { id: 1, name: "Demo Shop", name_bn: "", slug: "demo-shop", role: "owner" },
    { id: 2, name: "Second Shop", name_bn: "", slug: "second-shop", role: "owner" },
  ],
  businessId: 1,
  loading: false,
};

vi.mock("@/lib/auth", () => ({
  useAuth: () => ({
    user: { id: 1, email: "owner@example.com", full_name: "Owner", phone: "" },
    loading: false,
    login: vi.fn(),
    logout: logoutMock,
  }),
}));

vi.mock("@/lib/business", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/business")>();
  return {
    ...actual,
    useBusiness: () => ({
      ...businessState,
      current: businessState.businesses.find((b) => b.id === businessState.businessId) ?? null,
      switchBusiness: switchBusinessMock,
      reload: vi.fn(),
    }),
    useBusinessId: () => businessState.businessId,
  };
});

import AppShell from "./AppShell";

function renderShell() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/inbox"]}>
        <Routes>
          <Route element={<AppShell />}>
            <Route path="/inbox" element={<div>Inbox content</div>} />
            <Route path="/analytics" element={<div>Analytics content</div>} />
          </Route>
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("AppShell", () => {
  beforeEach(() => {
    cleanup();
    localStorage.clear();
    switchBusinessMock.mockReset();
  });

  it("toggles rail collapse and persists it", async () => {
    const user = userEvent.setup();
    renderShell();
    const toggle = screen.getByRole("button", { name: /collapse navigation/i });
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    await user.click(toggle);
    expect(screen.getByRole("button", { name: /expand navigation/i })).toHaveAttribute("aria-expanded", "false");
    expect(localStorage.getItem("asc.railCollapsed")).toBe("1");
    expect(screen.getByRole("link", { name: "Inbox" })).toBeInTheDocument();
  });

  it("switches business through the switcher", async () => {
    const user = userEvent.setup();
    renderShell();
    await user.selectOptions(screen.getByLabelText("Business"), "2");
    expect(switchBusinessMock).toHaveBeenCalledWith(2);
  });

  it("opens the command palette with Ctrl+K, filters and navigates", async () => {
    const user = userEvent.setup();
    renderShell();
    await user.keyboard("{Control>}k{/Control}");
    expect(await screen.findByRole("dialog", { name: "Command palette" })).toBeInTheDocument();
    await user.type(screen.getByLabelText("Search pages or actions…"), "analytics");
    expect(screen.queryByRole("option", { name: /Open inbox/i })).not.toBeInTheDocument();
    await user.click(screen.getByRole("option", { name: /Analytics/i }));
    expect(await screen.findByText("Analytics content")).toBeInTheDocument();
  });

  it("logs out from the top bar", async () => {
    const user = userEvent.setup();
    renderShell();
    await user.click(screen.getByRole("button", { name: "Log out" }));
    expect(logoutMock).toHaveBeenCalled();
  });
});
