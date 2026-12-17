import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import userEvent from "@testing-library/user-event";
import "@/lib/i18n";
import { OnboardingChecklist } from "./OnboardingChecklist";

describe("OnboardingChecklist", () => {
  it("shows progress, links and calls dismiss", async () => {
    const user = userEvent.setup();
    const onDismiss = vi.fn();
    render(
      <MemoryRouter>
        <OnboardingChecklist
          checklist={[
            { key: "add_knowledge", done: true },
            { key: "connect_store", done: false },
            { key: "test_bot", done: false },
            { key: "add_widget", done: false },
          ]}
          onDismiss={onDismiss}
        />
      </MemoryRouter>,
    );
    expect(screen.getByRole("heading", { name: "Get your bot live" })).toBeInTheDocument();
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "25");
    expect(screen.getAllByRole("link", { name: "View all" })[0]).toHaveAttribute(
      "href",
      "/connections",
    );
    await user.click(screen.getByRole("button", { name: "Dismiss" }));
    expect(onDismiss).toHaveBeenCalled();
  });
});
