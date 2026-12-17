import { beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import "@/lib/i18n";

const loginMock = vi.fn();
const authState = { user: null as null | { id: number; email: string; full_name: string }, loading: false };

vi.mock("@/lib/auth", () => ({
  useAuth: () => ({
    user: authState.user,
    loading: authState.loading,
    login: loginMock,
    logout: vi.fn(),
  }),
}));

import LoginPage from "./LoginPage";

function renderLogin() {
  return render(
    <MemoryRouter initialEntries={["/login"]}>
      <LoginPage />
    </MemoryRouter>,
  );
}

describe("LoginPage", () => {
  beforeEach(() => {
    cleanup();
    loginMock.mockReset();
    authState.user = null;
  });

  it("validates fields and shows localized errors", async () => {
    const user = userEvent.setup();
    renderLogin();
    await user.click(screen.getByRole("button", { name: /sign in/i }));
    expect(screen.getByText("Enter a valid email address.")).toBeInTheDocument();
    expect(screen.getByText("Password is required.")).toBeInTheDocument();
    expect(loginMock).not.toHaveBeenCalled();
  });

  it("calls login and shows an error when credentials fail", async () => {
    const user = userEvent.setup();
    loginMock.mockRejectedValueOnce(new Error("bad credentials"));
    renderLogin();
    await user.type(screen.getByLabelText("Email"), "owner@demo.local");
    await user.type(screen.getByLabelText("Password"), "wrong-pass");
    await user.click(screen.getByRole("button", { name: /sign in/i }));
    await waitFor(() => expect(loginMock).toHaveBeenCalledWith("owner@demo.local", "wrong-pass"));
    expect(await screen.findByRole("alert")).toHaveTextContent(/could not sign in/i);
  });
});
