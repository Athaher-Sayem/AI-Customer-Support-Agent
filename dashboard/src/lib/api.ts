const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "";

export class ApiError extends Error {
  status: number;
  detail: string;
  fields?: Record<string, unknown>;
  constructor(status: number, detail: string, fields?: Record<string, unknown>) {
    super(detail);
    this.status = status;
    this.detail = detail;
    this.fields = fields;
  }
}

export function getAccessToken(): string | null {
  return localStorage.getItem("asc.access");
}

export function getRefreshToken(): string | null {
  return localStorage.getItem("asc.refresh");
}

export function setTokens(access: string, refresh?: string) {
  localStorage.setItem("asc.access", access);
  if (refresh) localStorage.setItem("asc.refresh", refresh);
}

export function clearTokens() {
  localStorage.removeItem("asc.access");
  localStorage.removeItem("asc.refresh");
}

type ApiOptions = {
  method?: string;
  body?: unknown;
  formData?: FormData;
  businessId?: number | string | null;
  skipAuth?: boolean;
  headers?: Record<string, string>;
};

async function parseError(response: Response): Promise<ApiError> {
  let detail = response.statusText || `Request failed (${response.status})`;
  let fields: Record<string, unknown> | undefined;
  try {
    const data = await response.json();
    if (typeof data?.detail === "string") detail = data.detail;
    else if (Array.isArray(data?.detail)) detail = data.detail.join(" ");
    else if (data && typeof data === "object") {
      fields = data as Record<string, unknown>;
      const first = Object.values(data)[0];
      if (Array.isArray(first)) detail = String(first[0]);
      else if (typeof first === "string") detail = first;
    }
  } catch {
    // ignore non-JSON error bodies
  }
  return new ApiError(response.status, detail, fields);
}

async function requestWithToken(url: string, init: RequestInit): Promise<Response> {
  return fetch(url, init);
}

export async function apiFetch<T = unknown>(path: string, options: ApiOptions = {}): Promise<T> {
  const { method = "GET", body, formData, businessId, skipAuth, headers = {} } = options;
  const buildInit = (token: string | null): RequestInit => {
    const finalHeaders: Record<string, string> = { ...headers };
    if (!formData && body !== undefined) finalHeaders["Content-Type"] = "application/json";
    if (token) finalHeaders.Authorization = `Bearer ${token}`;
    if (businessId !== undefined && businessId !== null && businessId !== "") {
      finalHeaders["X-Business-ID"] = String(businessId);
    }
    return {
      method,
      headers: finalHeaders,
      body: formData ?? (body !== undefined ? JSON.stringify(body) : undefined),
    };
  };

  const token = skipAuth ? null : getAccessToken();
  let response = await requestWithToken(`${API_BASE}${path}`, buildInit(token));

  if (response.status === 401 && !skipAuth && getRefreshToken()) {
    const refresh = getRefreshToken();
    const refreshResponse = await fetch(`${API_BASE}/api/v1/auth/token/refresh/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh }),
    });
    if (refreshResponse.ok) {
      const refreshed = (await refreshResponse.json()) as { access: string };
      setTokens(refreshed.access);
      response = await requestWithToken(`${API_BASE}${path}`, buildInit(refreshed.access));
    }
  }

  if (!response.ok) throw await parseError(response);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export type Paginated<T> = { count: number; next: string | null; previous: string | null; results: T[] };
