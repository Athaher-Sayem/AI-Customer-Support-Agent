import { apiFetch } from "@/lib/api";
import { getStoredBusinessId } from "@/lib/business";

export type ConnectionStatus =
  | "pending"
  | "cloning"
  | "detecting"
  | "extracting"
  | "introspecting"
  | "merging"
  | "proposing"
  | "mapping_ready"
  | "confirmed"
  | "failed";

export type ConnectionSummary = {
  id: number;
  repo_url: string;
  branch: string;
  db_engine: string;
  db_host: string;
  db_port: number | null;
  db_name: string;
  db_user: string;
  db_schema: string;
  db_ssl_mode: string;
  status: ConnectionStatus;
  error_message: string;
  has_write_access: boolean | null;
  write_access_warning: string;
  last_synced_at: string | null;
  created_at: string;
  updated_at: string;
};

export type StackReport = {
  language?: string;
  framework?: string;
  orm?: string;
  db_engine?: string | null;
  evidence?: string[];
};

export type SchemaColumn = {
  name: string;
  type: string;
  nullable?: boolean;
  primary_key?: boolean;
  unique?: boolean;
  default?: string | null;
  comment?: string | null;
};

export type SchemaTable = {
  name: string;
  columns: SchemaColumn[];
  primary_key?: string[];
  foreign_keys?: Array<{ columns: string[]; ref_table: string; ref_columns?: string[] }>;
};

export type MappingRowData = {
  concept: string;
  table_name: string;
  column_name: string;
  config: Record<string, unknown>;
  confidence: number;
  confirmed: boolean;
  needs_review: boolean;
  updated_at?: string;
};

export type IngestionEvent = {
  step: string;
  level: string;
  message: string;
  created_at: string;
};

export type ConnectionDetail = ConnectionSummary & {
  stack_report: StackReport;
  schema_snapshot: { source: string; canonical: { tables?: SchemaTable[]; enums?: Record<string, string[]> } } | null;
  mappings: MappingRowData[];
  repo_snapshot: {
    commit_sha: string;
    file_count: number;
    size_bytes: number;
    created_at: string;
  } | null;
  events?: IngestionEvent[];
};

export type ConnectionCreatePayload = {
  repo_url: string;
  branch?: string;
  repo_token?: string;
  db_engine?: string;
  db_host?: string;
  db_port?: number | null;
  db_name?: string;
  db_user?: string;
  db_password?: string;
  db_ssl_mode?: string;
  db_schema?: string;
};

export type MappingInput = {
  concept: string;
  table_name: string;
  column_name?: string;
  config?: Record<string, unknown>;
  confidence?: number;
};

export const ACTIVE_STATUSES: ConnectionStatus[] = [
  "pending",
  "cloning",
  "detecting",
  "extracting",
  "introspecting",
  "merging",
  "proposing",
];

export const REQUIRED_CONCEPTS = [
  "customers",
  "products",
  "orders",
  "order_items",
  "order_status",
  "total",
];

export const OPTIONAL_CONCEPTS = [
  "order_ref",
  "order_customer_fk",
  "order_item_order_fk",
  "order_item_product_fk",
  "order_item_quantity",
  "order_item_unit_price",
  "product_name",
  "product_price",
  "product_sku",
  "stock_quantity",
  "tracking_number",
  "payment_status",
  "created_at",
  "phone",
  "email",
];

export const ALL_CONCEPTS = [...REQUIRED_CONCEPTS, ...OPTIONAL_CONCEPTS];

export const STATUS_LABEL_KEYS: Record<ConnectionStatus, string> = {
  pending: "statusPending",
  cloning: "statusCloning",
  detecting: "statusDetecting",
  extracting: "statusExtracting",
  introspecting: "statusIntrospecting",
  merging: "statusMerging",
  proposing: "statusProposing",
  mapping_ready: "statusMappingReady",
  confirmed: "statusConfirmed",
  failed: "statusFailed",
};

function businessId() {
  return getStoredBusinessId();
}

export function listConnections() {
  return apiFetch<ConnectionSummary[]>("/api/v1/dashboard/connections/", {
    businessId: businessId(),
  });
}

export function createConnection(payload: ConnectionCreatePayload) {
  return apiFetch<ConnectionSummary>("/api/v1/dashboard/connections/", {
    method: "POST",
    body: payload,
    businessId: businessId(),
  });
}

export function getConnection(id: number) {
  return apiFetch<ConnectionDetail>(`/api/v1/dashboard/connections/${id}/`, {
    businessId: businessId(),
  });
}

export function saveConnectionMapping(id: number, mappings: MappingInput[]) {
  return apiFetch<ConnectionDetail>(`/api/v1/dashboard/connections/${id}/mapping/`, {
    method: "POST",
    body: { mappings },
    businessId: businessId(),
  });
}

export function confirmConnectionMapping(id: number) {
  return apiFetch<ConnectionDetail>(`/api/v1/dashboard/connections/${id}/confirm/`, {
    method: "POST",
    businessId: businessId(),
  });
}

export function resyncConnection(id: number) {
  return apiFetch<ConnectionSummary>(`/api/v1/dashboard/connections/${id}/resync/`, {
    method: "POST",
    businessId: businessId(),
  });
}

export function askConnectionTestQuestion(message: string) {
  return apiFetch<{
    conversation_id?: string;
    reply: string;
    language: string;
    needs_human: boolean;
    message_id?: number | null;
  }>("/api/v1/dashboard/test-chat/", {
    method: "POST",
    body: { message },
    businessId: businessId(),
  });
}

export function isActiveStatus(status: string): boolean {
  return (ACTIVE_STATUSES as string[]).includes(status);
}

export function conceptLabelKey(concept: string): string {
  return `concept_${concept}`;
}

export const REPO_URL_PATTERN =
  /^https:\/\/github\.com\/[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+?(?:\.git)?\/?$/;
