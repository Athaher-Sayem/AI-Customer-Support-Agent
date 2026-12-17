import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, apiFetch: vi.fn() };
});

import { apiFetch } from "@/lib/api";
import { renderWithProviders } from "@/test/utils";
import SettingsPage from "./SettingsPage";

const mockApi = vi.mocked(apiFetch);

type Options = { method?: string; body?: unknown };

const widgetSettings = {
  brand_color: "#0E6B57",
  logo_url: "",
  widget_greeting_en: "Hi! How can I help you today?",
  widget_greeting_bn: "আসসালামু আলাইকুম! কীভাবে সাহায্য করতে পারি?",
  quick_replies: { en: ["Where is my order?"], bn: ["আমার অর্ডার কোথায়?"] },
  launcher_position: "right",
  launcher_shape: "circle",
  powered_by: true,
};

const businessSettings = {
  name: "Demo Shop",
  name_bn: "ডেমো শপ",
  escalation_email: "support@example.com",
  business_hours: { days: [0, 1, 2, 3, 4], open: "09:00", close: "18:00" },
  supported_languages: ["en", "bn"],
  default_language: "en",
  timezone: "Asia/Dhaka",
};

const keys = [
  {
    id: 11,
    name: "Default",
    public_key: "wk_demo_public_key_123456",
    is_active: true,
    allowed_domains: ["example.com"],
    created_at: "2026-12-18T09:00:00Z",
  },
];

function setupApi(handler?: (path: string, options?: Options) => unknown) {
  mockApi.mockImplementation(async (path: string, options?: Options) => {
    const method = options?.method ?? "GET";
    if (handler) {
      const custom = handler(path, options);
      if (custom !== undefined) return custom;
    }
    if (method === "GET" && path === "/api/v1/dashboard/settings/widget/") return widgetSettings;
    if (method === "PATCH" && path === "/api/v1/dashboard/settings/widget/") {
      return { ...widgetSettings, ...(options?.body as object) };
    }
    if (method === "GET" && path === "/api/v1/dashboard/settings/business/") return businessSettings;
    if (method === "PATCH" && path === "/api/v1/dashboard/settings/business/") {
      return { ...businessSettings, ...(options?.body as object) };
    }
    if (method === "GET" && path === "/api/v1/dashboard/settings/widget-keys/") return keys;
    if (method === "PATCH" && path === "/api/v1/dashboard/settings/widget-keys/11/") {
      return { ...keys[0], allowed_domains: (options?.body as { allowed_domains: string[] }).allowed_domains };
    }
    if (method === "POST" && path === "/api/v1/dashboard/onboarding/actions/") {
      return { onboarding_meta: { embed_copied: true } };
    }
    if (method === "POST" && path === "/api/v1/dashboard/settings/widget-keys/11/rotate/") {
      return { ...keys[0], id: 12, public_key: "wk_rotated_new_key_987654", name: "Default (rotated)" };
    }
    if (method === "POST" && path === "/api/v1/dashboard/settings/logo/") {
      return { logo_url: "/media/logos/1/logo.png" };
    }
    throw new Error(`Unexpected ${method} ${path}`);
  });
}

describe("SettingsPage", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("asc.businessId", "1");
    mockApi.mockReset();
    setupApi();
  });

  it("updates the live preview for color, greeting, quick replies, shape and powered-by", async () => {
    const user = userEvent.setup();
    renderWithProviders(<SettingsPage />);
    expect(await screen.findByTestId("widget-preview")).toBeInTheDocument();
    expect(screen.getByTestId("preview-greeting")).toHaveTextContent("Hi! How can I help you today?");
    fireEvent.change(screen.getByLabelText("Brand color"), { target: { value: "#0B5CAD" } });
    expect(screen.getByTestId("preview-brand").style.backgroundColor).not.toBe("");
    fireEvent.change(screen.getByLabelText("Brand color"), { target: { value: "#0E6B57" } });
    fireEvent.change(screen.getByLabelText("Greeting (English)"), {
      target: { value: "Welcome to Demo Shop" },
    });
    expect(screen.getByTestId("preview-greeting")).toHaveTextContent("Welcome to Demo Shop");
    await user.click(screen.getAllByRole("button", { name: "Add reply" })[0]);
    const replyInputs = screen.getAllByLabelText(/Quick replies en/);
    fireEvent.change(replyInputs[1], { target: { value: "Track my order" } });
    expect(screen.getByTestId("preview-quick-replies")).toHaveTextContent("Track my order");
    fireEvent.change(screen.getByLabelText("Shape"), { target: { value: "rounded" } });
    expect(screen.getByTestId("preview-launcher")).toHaveAttribute("data-shape", "rounded");
    fireEvent.click(screen.getByLabelText("Show “Powered by”"));
    expect(screen.queryByTestId("preview-powered-by")).not.toBeInTheDocument();
  });

  it("rejects mid-contrast color, disables save and accepts brand green", async () => {
    renderWithProviders(<SettingsPage />);
    const colorInput = await screen.findByLabelText("Brand color");
    fireEvent.change(colorInput, { target: { value: "#808080" } });
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Choose a lighter or darker color so text stays readable.",
    );
    expect(screen.getByRole("button", { name: "Save" })).toBeDisabled();
    fireEvent.change(colorInput, { target: { value: "#0E6B57" } });
    expect(screen.getByRole("button", { name: "Save" })).not.toBeDisabled();
  });

  it("quick reply editor adds and removes replies with a max of six", async () => {
    const user = userEvent.setup();
    renderWithProviders(<SettingsPage />);
    await screen.findByTestId("widget-preview");
    for (let i = 0; i < 5; i += 1) {
      await user.click(screen.getAllByRole("button", { name: "Add reply" })[0]);
    }
    expect(screen.getAllByLabelText(/Quick replies en/).length).toBe(6);
    expect(screen.getAllByRole("button", { name: "Add reply" })[0]).toBeDisabled();
    const removeButtons = screen.getAllByRole("button", { name: "Remove reply" });
    await user.click(removeButtons[0]);
    expect(screen.getAllByLabelText(/Quick replies en/).length).toBe(5);
  });

  it("shows inline error for an invalid logo upload", async () => {
    renderWithProviders(<SettingsPage />);
    await screen.findByTestId("widget-preview");
    const fileInput = screen.getByLabelText("Logo");
    const badFile = new File(["hello"], "logo.txt", { type: "text/plain" });
    fireEvent.change(fileInput, { target: { files: [badFile] } });
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Upload a PNG, JPG or WebP image under 512 KB.",
    );
  });

  it("saves widget settings with PATCH and shows a saved state", async () => {
    const user = userEvent.setup();
    renderWithProviders(<SettingsPage />);
    await screen.findByTestId("widget-preview");
    fireEvent.change(screen.getByLabelText("Greeting (English)"), {
      target: { value: "Updated greeting" },
    });
    await user.click(screen.getByRole("button", { name: "Save" }));
    expect(await screen.findByRole("status")).toHaveTextContent("Saved");
    const call = mockApi.mock.calls.find(
      ([path, options]) =>
        path === "/api/v1/dashboard/settings/widget/" && (options as Options)?.method === "PATCH",
    );
    expect(call).toBeTruthy();
    expect((call![1] as Options).body).toMatchObject({ widget_greeting_en: "Updated greeting" });
  });

  it("validates business hours and patches business settings", async () => {
    const user = userEvent.setup();
    renderWithProviders(<SettingsPage />);
    await screen.findByTestId("widget-preview");
    await user.click(screen.getByRole("tab", { name: "Business profile" }));
    expect(await screen.findByLabelText("Business name")).toHaveValue("Demo Shop");
    for (const day of ["Mon", "Tue", "Wed", "Thu", "Fri"]) {
      await user.click(screen.getByLabelText(day));
    }
    await user.click(screen.getByLabelText("Sat"));
    await user.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => {
      const call = mockApi.mock.calls.find(
        ([path, options]) =>
          path === "/api/v1/dashboard/settings/business/" &&
          (options as Options)?.method === "PATCH",
      );
      expect(call).toBeTruthy();
      expect((call![1] as Options).body).toMatchObject({
        business_hours: { days: [5], open: "09:00", close: "18:00" },
      });
    });
    await user.click(screen.getByLabelText("Sat"));
    fireEvent.change(screen.getByLabelText("Open"), { target: { value: "" } });
    await user.click(screen.getByLabelText("Mon"));
    await user.click(screen.getByRole("button", { name: "Save" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("valid open and close times");
  });

  it("copies the embed snippet, marks onboarding and rotates keys after confirmation", async () => {
    const user = userEvent.setup();
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
    renderWithProviders(<SettingsPage />);
    await screen.findByTestId("widget-preview");
    await user.click(screen.getByRole("tab", { name: "Widget keys" }));
    expect(await screen.findByLabelText("Public key")).toHaveValue("•".repeat(24));
    expect(screen.queryByText("wk_demo_public_key_123456")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Reveal key" }));
    expect(screen.getByLabelText("Public key")).toHaveValue("wk_demo_public_key_123456");
    await user.click(screen.getByRole("button", { name: "Copy" }));
    await waitFor(() =>
      expect(mockApi).toHaveBeenCalledWith(
        "/api/v1/dashboard/onboarding/actions/",
        expect.objectContaining({ method: "POST", body: { action: "embed_copied" } }),
      ),
    );
    expect(writeText).toHaveBeenCalledWith(expect.stringContaining("data-key=\"wk_demo_public_key_123456\""));

    await user.click(screen.getByRole("button", { name: "Rotate key" }));
    expect(await screen.findByRole("dialog", { name: "Rotate this widget key?" })).toBeInTheDocument();
    expect(mockApi).not.toHaveBeenCalledWith(
      "/api/v1/dashboard/settings/widget-keys/11/rotate/",
      expect.anything(),
    );
    await user.click(screen.getByRole("button", { name: "Rotate" }));
    expect(await screen.findByDisplayValue("wk_rotated_new_key_987654")).toBeInTheDocument();
  });
});
