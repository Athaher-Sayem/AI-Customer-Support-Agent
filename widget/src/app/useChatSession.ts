import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { WidgetApi, WidgetApiError, type PollResponse } from "../api";
import type { WidgetConfig, WidgetLanguage } from "../config";
import { clearSession, loadSession, saveSession, type StoredMessage } from "../storage";
import { usePolling } from "./usePolling";

export const DEMO_ORDER_CARD = {
  type: "order_card",
  order_ref: "ORD-2026-000101",
  status: "delivered",
  status_label_en: "Delivered",
  status_label_bn: "ডেলিভারি সম্পন্ন",
  terminal: false,
  courier: null,
  tracking_number: "ASC-TRK-101",
  estimated_delivery: null,
  steps: [
    { key: "placed", label_en: "Placed", label_bn: "অর্ডার হয়েছে", done: true },
    { key: "confirmed", label_en: "Confirmed", label_bn: "নিশ্চিত হয়েছে", done: true },
    { key: "shipped", label_en: "Shipped", label_bn: "পাঠানো হয়েছে", done: true },
    { key: "out_for_delivery", label_en: "Out for delivery", label_bn: "ডেলিভারির পথে", done: true },
    { key: "delivered", label_en: "Delivered", label_bn: "ডেলিভারি সম্পন্ন", done: true },
  ],
};

function scriptedDemoMessages(): StoredMessage[] {
  return [
    {
      id: "demo-1",
      role: "customer",
      content: "আমার অর্ডার কোথায়? অর্ডার নম্বর ORD-2026-000101",
      language: "bn",
    },
    {
      id: "demo-2",
      role: "bot",
      content: "আপনার অর্ডারটি ডেলিভারি সম্পন্ন হয়েছে। নিচে সর্বশেষ অবস্থা দেখুন।",
      language: "bn",
      ui: [DEMO_ORDER_CARD],
    },
  ];
}

type UiBlock = Record<string, unknown> & { type?: string };

function toMessage(raw: PollResponse["messages"][number]): StoredMessage {
  return {
    id: raw.id,
    role: raw.role as StoredMessage["role"],
    content: raw.content,
    language: raw.language || "en",
    sources: raw.sources ?? [],
    ui: (raw.ui as UiBlock[] | undefined) ?? [],
    feedback: raw.feedback || "",
    sender_name: raw.sender_name || "",
  };
}

export type ChatSession = ReturnType<typeof useChatSession>;

export function useChatSession({
  apiBase,
  widgetKey,
  config,
  language,
  demo,
  minimizedRef,
  onUnread,
}: {
  apiBase: string;
  widgetKey: string;
  config: WidgetConfig;
  language: WidgetLanguage;
  demo: string;
  minimizedRef: { current: boolean };
  onUnread: () => void;
}) {
  const stored = useMemo(() => loadSession(widgetKey), [widgetKey]);
  const initialMessages = useMemo<StoredMessage[]>(() => {
    if (stored) return stored.messages;
    if (demo === "order-bn") return scriptedDemoMessages();
    return [];
  }, [stored, demo]);

  const [messages, setMessages] = useState<StoredMessage[]>(initialMessages);
  const messagesRef = useRef(messages);
  const [sessionId, setSessionId] = useState<string | null>(stored?.sessionId ?? null);
  const sessionIdRef = useRef<string | null>(stored?.sessionId ?? null);
  const sessionTokenRef = useRef<string>(stored?.sessionToken ?? "");
  const api = useMemo(() => new WidgetApi(apiBase, widgetKey), [apiBase, widgetKey]);
  if (stored?.sessionToken) api.setSessionToken(stored.sessionToken);

  const lastKnownIdRef = useRef<number>(
    initialMessages.reduce((max, message) => {
      const numeric = typeof message.id === "number" ? message.id : Number(message.id);
      return Number.isFinite(numeric) ? Math.max(max, numeric) : max;
    }, 0),
  );
  const sequenceRef = useRef(0);
  const languageRef = useRef(language);
  languageRef.current = language;
  const configRef = useRef(config);
  configRef.current = config;
  const demoActiveRef = useRef(demo === "order-bn" && !stored);
  const pollingBusyRef = useRef(false);

  const [sending, setSending] = useState(false);
  const [connectionLost, setConnectionLost] = useState(false);
  const [rateLimited, setRateLimited] = useState(false);
  const [sessionExpired, setSessionExpired] = useState(false);
  const [retryText, setRetryText] = useState<string | null>(null);
  const failedLocalIdRef = useRef<string | null>(null);
  const [conversationStatus, setConversationStatus] = useState("bot");
  const [csatRequested, setCsatRequested] = useState(false);
  const [csatSubmitted, setCsatSubmitted] = useState(false);
  const [teammateJoined, setTeammateJoined] = useState(false);
  const [teammateDismissed, setTeammateDismissed] = useState(false);
  const [feedbackThanksIds, setFeedbackThanksIds] = useState<number[]>([]);

  useEffect(() => {
    messagesRef.current = messages;
  }, [messages]);

  const updateMessages = useCallback((updater: (previous: StoredMessage[]) => StoredMessage[]) => {
    const next = updater(messagesRef.current);
    messagesRef.current = next;
    setMessages(next);
  }, []);

  useEffect(() => {
    if (!sessionId) return;
    saveSession(widgetKey, {
      sessionId,
      sessionToken: sessionTokenRef.current,
      messages: messagesRef.current.filter((message) => !message.pending),
      language,
    });
  }, [messages, sessionId, language, widgetKey]);

  const handleSessionExpired = useCallback(() => {
    clearSession(widgetKey);
    sessionIdRef.current = null;
    sessionTokenRef.current = "";
    api.setSessionToken("");
    setSessionId(null);
    setSessionExpired(true);
    setRetryText(null);
    setSending(false);
  }, [api, widgetKey]);

  const ensureSession = useCallback(async () => {
    if (sessionIdRef.current) return sessionIdRef.current;
    const created = await api.createSession(languageRef.current);
    sessionIdRef.current = created.id;
    sessionTokenRef.current = created.session_token;
    api.setSessionToken(created.session_token);
    setSessionId(created.id);
    setSessionExpired(false);
    const greeting: StoredMessage = {
      id: `greeting-${created.id.slice(0, 8)}`,
      role: "bot",
      content: created.greeting || configRef.current.greeting[languageRef.current],
      language: created.language || languageRef.current,
    };
    updateMessages((previous) => (previous.length ? previous : [greeting]));
    return created.id;
  }, [api, updateMessages]);

  const mergeServerMessages = useCallback(
    (incoming: PollResponse["messages"]) => {
      if (!incoming.length) return;
      const sorted = [...incoming].sort((a, b) => Number(a.id) - Number(b.id));
      let newNonCustomer = false;
      updateMessages((previous) => {
        const next = [...previous];
        for (const raw of sorted) {
          const message = toMessage(raw);
          const existingIndex = next.findIndex((item) => item.id === message.id);
          if (existingIndex >= 0) {
            next[existingIndex] = { ...next[existingIndex], ...message };
            continue;
          }
          if (message.role === "customer") {
            const localIndex = next.findIndex(
              (item) =>
                typeof item.id === "string" &&
                item.id.startsWith("local-") &&
                item.content === message.content,
            );
            if (localIndex >= 0) {
              next[localIndex] = message;
              continue;
            }
          }
          next.push(message);
          if (message.role !== "customer") newNonCustomer = true;
        }
        return next;
      });
      if (newNonCustomer && minimizedRef.current) onUnread();
      lastKnownIdRef.current = Math.max(
        lastKnownIdRef.current,
        ...sorted.map((item) => Number(item.id) || 0),
      );
    },
    [minimizedRef, onUnread, updateMessages],
  );

  const pollOnce = useCallback(async () => {
    const currentId = sessionIdRef.current;
    if (!currentId || pollingBusyRef.current) return;
    pollingBusyRef.current = true;
    try {
      const result = await api.pollMessages(currentId, lastKnownIdRef.current);
      mergeServerMessages(result.messages);
      if (result.conversation_status) setConversationStatus(result.conversation_status);
      if (result.conversation_status === "with_human") setTeammateJoined(true);
      if (result.csat_requested !== undefined) setCsatRequested(Boolean(result.csat_requested));
      setConnectionLost(false);
    } catch (error) {
      if (error instanceof WidgetApiError) {
        if (error.status === 403) handleSessionExpired();
        else if (error.status === 429) setRateLimited(true);
        else if (error.status === 0 || error.status >= 500) setConnectionLost(true);
      }
    } finally {
      pollingBusyRef.current = false;
    }
  }, [api, handleSessionExpired, mergeServerMessages]);

  usePolling({
    enabled: Boolean(sessionId) && !sessionExpired,
    intervalMs: Math.max(1, config.poll_interval_seconds || 3) * 1000,
    onTick: pollOnce,
  });

  const sendMessage = useCallback(
    async (text: string, options: { addOptimistic?: boolean; localId?: string } = {}) => {
      const cleaned = text.trim();
      if (!cleaned || sending) return false;
      const addOptimistic = options.addOptimistic !== false;
      demoActiveRef.current = false;
      let localId = options.localId ?? failedLocalIdRef.current;
      if (addOptimistic) {
        sequenceRef.current += 1;
        localId = `local-${Date.now()}-${sequenceRef.current}`;
        const optimistic: StoredMessage = {
          id: localId,
          role: "customer",
          content: cleaned,
          language: languageRef.current,
          pending: true,
        };
        updateMessages((previous) => [...previous, optimistic]);
      }
      setSending(true);
      setConnectionLost(false);
      setRateLimited(false);
      setRetryText(null);
      setSessionExpired(false);
      try {
        const currentId = await ensureSession();
        const response = await api.sendMessage(currentId, cleaned);
        if (localId) {
          updateMessages((previous) =>
            previous.map((message) =>
              message.id === localId ? { ...message, pending: false, failed: false } : message,
            ),
          );
        }
        failedLocalIdRef.current = null;
        if (response.message_id) {
          lastKnownIdRef.current = Math.max(lastKnownIdRef.current, response.message_id);
          if (response.reply) {
            const botMessage: StoredMessage = {
              id: response.message_id,
              role: "bot",
              content: response.reply,
              language: response.language,
              sources: response.sources ?? [],
              ui: (response.ui as UiBlock[]) ?? [],
            };
            updateMessages((previous) =>
              previous.some((message) => message.id === botMessage.id)
                ? previous
                : [...previous, botMessage],
            );
          }
        }
        if (response.needs_human) setTeammateJoined(true);
        void pollOnce();
        return true;
      } catch (error) {
        if (localId) failedLocalIdRef.current = localId;
        setRetryText(cleaned);
        if (error instanceof WidgetApiError) {
          if (error.status === 403) handleSessionExpired();
          else if (error.status === 429) setRateLimited(true);
          else setConnectionLost(true);
        } else {
          setConnectionLost(true);
        }
        return false;
      } finally {
        setSending(false);
      }
    },
    [api, ensureSession, handleSessionExpired, pollOnce, sending, updateMessages],
  );

  const retrySend = useCallback(() => {
    if (!retryText) return Promise.resolve(false);
    return sendMessage(retryText, { addOptimistic: false, localId: failedLocalIdRef.current ?? undefined });
  }, [retryText, sendMessage]);

  const startOver = useCallback(() => {
    clearSession(widgetKey);
    sessionIdRef.current = null;
    sessionTokenRef.current = "";
    api.setSessionToken("");
    lastKnownIdRef.current = 0;
    failedLocalIdRef.current = null;
    demoActiveRef.current = false;
    messagesRef.current = [];
    setMessages([]);
    setSessionId(null);
    setSessionExpired(false);
    setConnectionLost(false);
    setRateLimited(false);
    setRetryText(null);
    setConversationStatus("bot");
    setCsatRequested(false);
    setCsatSubmitted(false);
    setTeammateJoined(false);
    setTeammateDismissed(false);
    setFeedbackThanksIds([]);
  }, [api, widgetKey]);

  const startNewChat = useCallback(() => {
    startOver();
  }, [startOver]);

  const submitFeedback = useCallback(
    async (messageId: number, rating: "up" | "down") => {
      const current = messagesRef.current.find((message) => message.id === messageId);
      if (!current || current.feedback) return false;
      const previousFeedback = current.feedback ?? "";
      updateMessages((previous) =>
        previous.map((message) =>
          message.id === messageId ? { ...message, feedback: rating } : message,
        ),
      );
      try {
        await api.sendFeedback(messageId, rating);
        if (rating === "down") {
          setFeedbackThanksIds((previous) =>
            previous.includes(messageId) ? previous : [...previous, messageId],
          );
        }
        return true;
      } catch (error) {
        updateMessages((previous) =>
          previous.map((message) =>
            message.id === messageId ? { ...message, feedback: previousFeedback } : message,
          ),
        );
        if (error instanceof WidgetApiError && error.status === 429) setRateLimited(true);
        return false;
      }
    },
    [api, updateMessages],
  );

  const submitCsat = useCallback(
    async (score: number, comment: string) => {
      const currentId = sessionIdRef.current;
      if (!currentId) return { ok: false, error: "missing session" };
      try {
        await api.sendCsat(currentId, score, comment);
        setCsatSubmitted(true);
        setCsatRequested(false);
        return { ok: true, error: "" };
      } catch (error) {
        if (error instanceof WidgetApiError && error.status === 409) {
          setCsatSubmitted(true);
          setCsatRequested(false);
          return { ok: true, error: "" };
        }
        const message =
          error instanceof WidgetApiError && error.status === 429
            ? "rate"
            : error instanceof Error
              ? error.message
              : "error";
        return { ok: false, error: message };
      }
    },
    [api],
  );

  return {
    messages,
    sessionId,
    sending,
    connectionLost,
    rateLimited,
    sessionExpired,
    retryText,
    conversationStatus,
    csatRequested,
    csatSubmitted,
    teammateJoined,
    teammateDismissed,
    setTeammateDismissed,
    feedbackThanksIds,
    sendMessage,
    retrySend,
    startOver,
    startNewChat,
    submitFeedback,
    submitCsat,
    demoActive: demoActiveRef.current,
    setRateLimited,
  };
}
