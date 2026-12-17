import type { WidgetConfig } from "./config";

export class WidgetApiError extends Error {
  status: number;
  detail: string;
  constructor(status: number, detail: string) {
    super(detail);
    this.name = "WidgetApiError";
    this.status = status;
    this.detail = detail;
  }
}

export type SessionResponse = {
  id: string;
  session_token: string;
  greeting: string;
  language: string;
};

export type SendResponse = {
  reply: string;
  language: string;
  sources: Array<Record<string, unknown>>;
  confidence: number;
  needs_human: boolean;
  ticket_id?: number | null;
  message_id?: number | null;
  ui: Array<Record<string, unknown>>;
};

export type PollResponse = {
  conversation_status: string;
  csat_requested?: boolean;
  messages: Array<{
    id: number;
    role: string;
    content: string;
    language: string;
    created_at?: string;
    sources?: Array<Record<string, unknown>>;
    confidence?: number | null;
    needs_human?: boolean;
    ui?: Array<Record<string, unknown>>;
    feedback?: string;
    sender_name?: string;
  }>;
};

export class WidgetApi {
  private baseUrl: string;
  private key: string;
  private sessionToken: string;
  constructor(baseUrl: string, key: string, sessionToken = "") {
    this.baseUrl = (baseUrl || "").replace(/\/+$/, "");
    this.key = key;
    this.sessionToken = sessionToken;
  }

  setSessionToken(token: string) {
    this.sessionToken = token;
  }

  private async request<T>(path: string, init: RequestInit = {}): Promise<T> {
    const headers: Record<string, string> = {
      "X-Widget-Key": this.key,
      ...(init.body ? { "Content-Type": "application/json" } : {}),
      ...(this.sessionToken ? { "X-Session-Token": this.sessionToken } : {}),
      ...((init.headers as Record<string, string> | undefined) ?? {}),
    };
    let response: Response;
    try {
      response = await fetch(`${this.baseUrl}${path}`, { ...init, headers });
    } catch {
      throw new WidgetApiError(0, "network_error");
    }
    if (!response.ok) {
      let detail = response.statusText || `Request failed (${response.status})`;
      try {
        const data = (await response.json()) as { detail?: string };
        if (typeof data?.detail === "string") detail = data.detail;
      } catch {
        // keep status text
      }
      throw new WidgetApiError(response.status, detail);
    }
    return (await response.json()) as T;
  }

  getConfig() {
    return this.request<WidgetConfig>("/api/v1/chat/widget-config/");
  }

  createSession(locale?: string) {
    return this.request<SessionResponse>("/api/v1/chat/sessions/", {
      method: "POST",
      body: JSON.stringify(locale ? { locale } : {}),
    });
  }

  sendMessage(sessionId: string, text: string, signal?: AbortSignal) {
    return this.request<SendResponse>(
      `/api/v1/chat/sessions/${encodeURIComponent(sessionId)}/messages/`,
      { method: "POST", body: JSON.stringify({ text }), signal },
    );
  }

  pollMessages(sessionId: string, after = 0) {
    return this.request<PollResponse>(
      `/api/v1/chat/sessions/${encodeURIComponent(sessionId)}/messages/?after=${Math.max(0, after)}`,
    );
  }

  sendFeedback(messageId: number, rating: "up" | "down") {
    return this.request<{ id: number; feedback: string }>(
      `/api/v1/chat/messages/${messageId}/feedback/`,
      { method: "POST", body: JSON.stringify({ rating }) },
    );
  }

  sendCsat(sessionId: string, score: number, comment = "") {
    return this.request<{ id: number; score: number; ticket_id: number }>(
      `/api/v1/chat/sessions/${encodeURIComponent(sessionId)}/csat/`,
      { method: "POST", body: JSON.stringify({ score, comment }) },
    );
  }
}
