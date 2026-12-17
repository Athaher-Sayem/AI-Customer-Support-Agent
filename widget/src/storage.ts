import type { WidgetLanguage } from "./config";

export type StoredMessage = {
  id: string | number;
  role: "customer" | "bot" | "agent" | "system";
  content: string;
  language?: string;
  sources?: Array<Record<string, unknown>>;
  ui?: Array<Record<string, unknown>>;
  feedback?: string;
  sender_name?: string;
  pending?: boolean;
  failed?: boolean;
};

export type StoredSession = {
  sessionId: string;
  sessionToken: string;
  messages: StoredMessage[];
  language: WidgetLanguage;
};

const PREFIX = "asc:session:";

export function loadSession(key: string): StoredSession | null {
  try {
    const raw = localStorage.getItem(PREFIX + key);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<StoredSession>;
    if (
      !parsed ||
      typeof parsed.sessionId !== "string" ||
      typeof parsed.sessionToken !== "string" ||
      !Array.isArray(parsed.messages)
    ) {
      return null;
    }
    return {
      sessionId: parsed.sessionId,
      sessionToken: parsed.sessionToken,
      messages: parsed.messages,
      language: parsed.language === "bn" ? "bn" : "en",
    };
  } catch {
    return null;
  }
}

export function saveSession(key: string, session: StoredSession): void {
  try {
    localStorage.setItem(PREFIX + key, JSON.stringify(session));
  } catch {
    // Private mode or quota exceeded: chat still works in memory.
  }
}

export function clearSession(key: string): void {
  try {
    localStorage.removeItem(PREFIX + key);
  } catch {
    // ignore storage failures
  }
}
