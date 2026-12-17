import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, apiFetch: vi.fn() };
});

vi.mock("@/lib/business", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/business")>();
  return { ...actual, useBusiness: vi.fn() };
});

import { apiFetch } from "@/lib/api";
import { useBusiness } from "@/lib/business";
import { renderWithProviders } from "@/test/utils";
import ConnectionsPage from "./ConnectionsPage";

const mockApi = vi.mocked(apiFetch);
const mockUseBusiness = vi.mocked(useBusiness);

type MockOptions = { method?: string; body?: unknown };

function setRole(role: "owner" | "agent") {
  mockUseBusiness.mockReturnValue({
    businesses: [
      { id: 1, name: "Demo Shop", name_bn: "", slug: "demo-shop", role },
    ],
    businessId: 1,
    current: { id: 1, name: "Demo Shop", name_bn: "", slug: "demo-shop", role },
    loading: false,
    switchBusiness: vi.fn(),
    reload: vi.fn(),
  });
}

function summary(overrides: Record<string, unknown> = {}) {
  return {
    id: 5,
    repo_url: "https://github.com/acme/node-prisma-shop",
    branch: "main",
    db_engine: "postgresql",
    db_host: "localhost",
    db_port: 5432,
    db_name: "shop",
    db_user: "readonly",
    db_schema: "",
    db_ssl_mode: "",
    status: "mapping_ready",
    error_message: "",
    has_write_access: false,
    write_access_warning: "",
    last_synced_at: "2026-12-18T10:00:00Z",
    created_at: "2026-12-18T09:00:00Z",
    updated_at: "2026-12-18T10:00:00Z",
    ...overrides,
  };
}

const tables = [
  {
    name: "ns_customers",
    columns: [
      { name: "id", type: "integer" },
      { name: "phone", type: "text" },
    ],
    primary_key: ["id"],
  },
  {
    name: "ns_products",
    columns: [
      { name: "id", type: "integer" },
      { name: "name", type: "text" },
    ],
    primary_key: ["id"],
  },
  {
    name: "ns_orders",
    columns: [
      { name: "id", type: "integer" },
      { name: "total", type: "numeric(10,2)" },
      { name: "status", type: "text" },
    ],
    primary_key: ["id"],
  },
  {
    name: "ns_order_items",
    columns: [
      { name: "id", type: "integer" },
      { name: "order_id", type: "integer" },
    ],
    primary_key: ["id"],
  },
];

function mappings(overrides: Record<string, unknown> = {}) {
  return [
    { concept: "customers", table_name: "ns_customers", column_name: "id", config: {}, confidence: 0.9, confirmed: false, needs_review: false },
    { concept: "products", table_name: "ns_products", column_name: "id", config: {}, confidence: 0.9, confirmed: false, needs_review: false },
    { concept: "orders", table_name: "ns_orders", column_name: "id", config: {}, confidence: 0.9, confirmed: false, needs_review: false },
    { concept: "order_items", table_name: "ns_order_items", column_name: "id", config: {}, confidence: 0.9, confirmed: false, needs_review: false },
    { concept: "order_status", table_name: "ns_orders", column_name: "status", config: {}, confidence: 0.7, confirmed: false, needs_review: false },
    { concept: "total", table_name: "ns_orders", column_name: "total", config: {}, confidence: 0.9, confirmed: false, needs_review: false },
  ].map((row) => (row.concept in overrides ? { ...row, ...(overrides[row.concept] as object) } : row));
}

function detail(overrides: Record<string, unknown> = {}) {
  const base = summary(overrides);
  return {
    ...base,
    stack_report: {
      language: "typescript",
      framework: "express",
      orm: "prisma",
      db_engine: "postgresql",
      evidence: ["schema.prisma", "package.json"],
    },
    schema_snapshot: { source: "merged", canonical: { tables, enums: {} } },
    mappings: mappings(),
    repo_snapshot: { commit_sha: "abc123", file_count: 7, size_bytes: 1200, created_at: "2026-12-18T09:00:00Z" },
    events: [],
    ...overrides,
  };
}

function mockList(rows: unknown[]) {
  mockApi.mockImplementation(async (path: string, options?: MockOptions) => {
    const method = options?.method ?? "GET";
    if (method === "GET" && path === "/api/v1/dashboard/connections/") return rows;
    throw new Error(`Unexpected ${method} ${path}`);
  });
}

async function openWizardFromList() {
  const user = userEvent.setup();
  renderWithProviders(<ConnectionsPage />);
  await user.click(await screen.findByRole("button", { name: "Connect a repository" }));
  return user;
}

describe("ConnectionsPage", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("asc.businessId", "1");
    mockApi.mockReset();
    setRole("owner");
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("shows empty state with CTA and confirmed/failed status badges in the list", async () => {
    mockList([]);
    const first = renderWithProviders(<ConnectionsPage />);
    expect(await screen.findByText("No connections yet")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Connect a repository" })).toBeInTheDocument();
    first.unmount();

    mockList([
      summary({ id: 1, status: "confirmed", repo_url: "https://github.com/acme/confirmed-shop" }),
      summary({ id: 2, status: "failed", error_message: "Repository too large", repo_url: "https://github.com/acme/failed-shop" }),
    ]);
    renderWithProviders(<ConnectionsPage />);
    expect(await screen.findByText("Confirmed")).toBeInTheDocument();
    expect(screen.getByText("Failed")).toBeInTheDocument();
    expect(screen.getByText("Repository too large")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Resync" }).length).toBe(2);
  });

  it("validates the repo URL before continuing and masks password fields", async () => {
    mockList([]);
    const user = await openWizardFromList();
    expect(screen.getByLabelText("Access token (optional)")).toHaveAttribute("type", "password");
    await user.type(screen.getByLabelText("GitHub repository URL"), "https://github.com.evil.com/a/b");
    await user.click(screen.getByRole("button", { name: "Continue" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("https://github.com/owner/repo");
    expect(mockApi).not.toHaveBeenCalledWith(
      "/api/v1/dashboard/connections/",
      expect.objectContaining({ method: "POST" }),
    );

    await user.clear(screen.getByLabelText("GitHub repository URL"));
    await user.type(screen.getByLabelText("GitHub repository URL"), "https://github.com/acme/shop");
    await user.click(screen.getByRole("button", { name: "Continue" }));
    const engine = await screen.findByLabelText("Database engine");
    await user.selectOptions(engine, "postgresql");
    expect(screen.getByLabelText("Database password")).toHaveAttribute("type", "password");
    expect(
      screen.getByText("Use a read-only database user. We never write to your database."),
    ).toBeInTheDocument();
  });

  it(
    "polls every 2 seconds until mapping is ready",
    async () => {
      let detailCalls = 0;
      mockApi.mockImplementation(async (path: string, options?: MockOptions) => {
        const method = options?.method ?? "GET";
        if (method === "POST" && path === "/api/v1/dashboard/connections/") {
          return summary({ status: "pending", stack_report: {}, schema_snapshot: null, mappings: [] });
        }
        if (method === "GET" && path === "/api/v1/dashboard/connections/") return [];
        if (method === "GET" && path === "/api/v1/dashboard/connections/5/") {
          detailCalls += 1;
          if (detailCalls === 1) {
            return detail({
              status: "extracting",
              stack_report: { language: "typescript", framework: "express", orm: "prisma", evidence: [] },
              schema_snapshot: null,
              mappings: [],
            });
          }
          return detail({ status: "mapping_ready" });
        }
        throw new Error(`Unexpected ${method} ${path}`);
      });
      renderWithProviders(<ConnectionsPage />);
      fireEvent.click(await screen.findByRole("button", { name: "Connect a repository" }));
      fireEvent.change(screen.getByLabelText("GitHub repository URL"), {
        target: { value: "https://github.com/acme/shop" },
      });
      fireEvent.click(screen.getByRole("button", { name: "Continue" }));
      fireEvent.click(await screen.findByRole("button", { name: "Start schema scan" }));
      expect(await screen.findByText("Extract schema")).toBeInTheDocument();
      expect(screen.queryByRole("heading", { name: "Review mapping" })).not.toBeInTheDocument();
      await waitFor(() => expect(detailCalls).toBeGreaterThanOrEqual(2), { timeout: 4500 });
      expect(await screen.findByRole("heading", { name: "Review mapping" })).toBeInTheDocument();
    },
    10000,
  );

  it("renders detected stack badges and the database write-access warning", async () => {
    mockList([
      summary({ id: 5, status: "mapping_ready", has_write_access: true, write_access_warning: "This database user can modify data. Create a read-only user for this connection." }),
    ]);
    mockApi.mockImplementation(async (path: string, options?: MockOptions) => {
      const method = options?.method ?? "GET";
      if (method === "GET" && path === "/api/v1/dashboard/connections/") return [summary({ status: "mapping_ready" })];
      if (method === "GET" && path === "/api/v1/dashboard/connections/5/") return detail({ status: "mapping_ready", has_write_access: true });
      throw new Error(`Unexpected ${method} ${path}`);
    });
    const user = userEvent.setup();
    renderWithProviders(<ConnectionsPage />);
    await user.click(await screen.findByRole("button", { name: "Review mapping" }));
    expect(await screen.findByText("typescript")).toBeInTheDocument();
    expect(screen.getByText("express")).toBeInTheDocument();
    expect(screen.getByText("prisma")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("This database user can modify data");
  });

  it("edits mapping columns, saves and requires all required concepts before confirming", async () => {
    const mappingMissingTotal = mappings().filter((row) => row.concept !== "total");
    mockApi.mockImplementation(async (path: string, options?: MockOptions) => {
      const method = options?.method ?? "GET";
      if (method === "GET" && path === "/api/v1/dashboard/connections/") return [summary()];
      if (method === "GET" && path === "/api/v1/dashboard/connections/5/") {
        return detail({ mappings: mappingMissingTotal });
      }
      if (method === "POST" && path === "/api/v1/dashboard/connections/5/mapping/") {
        return detail({ mappings: mappings() });
      }
      if (method === "POST" && path === "/api/v1/dashboard/connections/5/confirm/") {
        return detail({
          status: "confirmed",
          mappings: mappings().map((row) => ({ ...row, confirmed: true })),
        });
      }
      throw new Error(`Unexpected ${method} ${path}`);
    });
    const user = userEvent.setup();
    renderWithProviders(<ConnectionsPage />);
    await user.click(await screen.findByRole("button", { name: "Review mapping" }));
    await screen.findByRole("heading", { name: "Review mapping" });

    await user.click(screen.getByRole("button", { name: "Confirm mapping" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("total");
    expect(mockApi).not.toHaveBeenCalledWith(
      "/api/v1/dashboard/connections/5/confirm/",
      expect.anything(),
    );

    await user.selectOptions(screen.getByLabelText("Table: Order total"), "ns_orders");
    await user.click(screen.getByRole("button", { name: "Save mapping" }));
    await waitFor(() => {
      const call = mockApi.mock.calls.find(
        ([path, options]) =>
          path === "/api/v1/dashboard/connections/5/mapping/" &&
          (options as MockOptions | undefined)?.method === "POST",
      );
      expect(call).toBeTruthy();
      const body = (call![1] as MockOptions).body as { mappings: Array<{ concept: string; table_name: string; column_name: string }> };
      const total = body.mappings.find((row) => row.concept === "total");
      expect(total).toMatchObject({ table_name: "ns_orders", column_name: "id" });
    });

    await user.click(screen.getByRole("button", { name: "Confirm mapping" }));
    expect(await screen.findByRole("heading", { name: "Go live" })).toBeInTheDocument();
  });

  it("builds order_status value_map config from the editor", async () => {
    const user = userEvent.setup();
    mockApi.mockImplementation(async (path: string, options?: MockOptions) => {
      const method = options?.method ?? "GET";
      if (method === "GET" && path === "/api/v1/dashboard/connections/") return [summary()];
      if (method === "GET" && path === "/api/v1/dashboard/connections/5/") return detail();
      if (method === "POST" && path === "/api/v1/dashboard/connections/5/mapping/") {
        return detail();
      }
      throw new Error(`Unexpected ${method} ${path}`);
    });
    renderWithProviders(<ConnectionsPage />);
    await user.click(await screen.findByRole("button", { name: "Review mapping" }));
    const input = await screen.findByLabelText("Status values for delivered");
    fireEvent.change(input, { target: { value: "completed, done" } });
    expect(await screen.findByText("completed → delivered")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Save mapping" }));
    await waitFor(() => {
      const call = mockApi.mock.calls.find(
        ([path, options]) =>
          path === "/api/v1/dashboard/connections/5/mapping/" &&
          (options as MockOptions | undefined)?.method === "POST",
      );
      const body = (call![1] as MockOptions).body as {
        mappings: Array<{ concept: string; config?: { value_map?: Record<string, string[]> } }>;
      };
      const statusRow = body.mappings.find((row) => row.concept === "order_status");
      expect(statusRow?.config?.value_map?.delivered).toEqual(["completed", "done"]);
    });
  });

  it("asks a test question and shows the reply or escalation note", async () => {
    mockApi.mockImplementation(async (path: string, options?: MockOptions) => {
      const method = options?.method ?? "GET";
      if (method === "GET" && path === "/api/v1/dashboard/connections/") {
        return [summary({ status: "confirmed" })];
      }
      if (method === "GET" && path === "/api/v1/dashboard/connections/5/") {
        return detail({ status: "confirmed", mappings: mappings().map((row) => ({ ...row, confirmed: true })) });
      }
      if (method === "POST" && path === "/api/v1/dashboard/test-chat/") {
        return { conversation_id: "c1", reply: "ESCALATION: connecting you to a human.", language: "en", needs_human: true, message_id: null };
      }
      throw new Error(`Unexpected ${method} ${path}`);
    });
    const user = userEvent.setup();
    renderWithProviders(<ConnectionsPage />);
    await user.click(await screen.findByRole("button", { name: "Go live" }));
    expect(await screen.findByRole("heading", { name: "Go live" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Where is my order?" }));
    expect(await screen.findByText("ESCALATION: connecting you to a human.")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("escalated");
    expect(mockApi).toHaveBeenCalledWith(
      "/api/v1/dashboard/test-chat/",
      expect.objectContaining({ method: "POST", body: { message: "Where is my order?" } }),
    );
  });

  it("shows a sanitized failed state and retries the scan", async () => {
    let detailCalls = 0;
    mockApi.mockImplementation(async (path: string, options?: MockOptions) => {
      const method = options?.method ?? "GET";
      if (method === "GET" && path === "/api/v1/dashboard/connections/") return [summary({ status: "failed" })];
      if (method === "GET" && path === "/api/v1/dashboard/connections/5/") {
        detailCalls += 1;
        if (detailCalls === 1) {
          return detail({ status: "failed", error_message: "Clone failed for https://github.com/acme/shop" });
        }
        return detail({ status: "extracting", schema_snapshot: null, mappings: [] });
      }
      if (method === "POST" && path === "/api/v1/dashboard/connections/5/resync/") {
        return summary({ status: "pending" });
      }
      throw new Error(`Unexpected ${method} ${path}`);
    });
    const user = userEvent.setup();
    renderWithProviders(<ConnectionsPage />);
    await user.click(await screen.findByRole("button", { name: "Review mapping" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Clone failed");
    expect(screen.getByRole("heading", { name: "Scan failed" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Retry scan" }));
    await waitFor(() =>
      expect(mockApi).toHaveBeenCalledWith(
        "/api/v1/dashboard/connections/5/resync/",
        expect.objectContaining({ method: "POST" }),
      ),
    );
    expect(await screen.findByText("Extract schema")).toBeInTheDocument();
  });

  it("shows agent a read-only notice and hides mutation controls", async () => {
    setRole("agent");
    mockList([summary({ status: "mapping_ready" })]);
    renderWithProviders(<ConnectionsPage />);
    expect(
      await screen.findByText("Only the business owner can add or edit connections. You can view connection status here."),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Connect a repository" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Resync" })).not.toBeInTheDocument();
    expect(screen.getByText("Mapping ready")).toBeInTheDocument();
  });
});

