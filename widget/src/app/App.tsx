import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";

import type { WidgetConfig, WidgetLanguage } from "../config";
import { t } from "../i18n";
import type { StoredMessage } from "../storage";
import MarkdownLite from "./MarkdownLite";
import OrderCard, { type OrderCardBlock } from "./OrderCard";
import VerificationForm from "./VerificationForm";
import { useChatSession } from "./useChatSession";

type ProductItem = {
  ref?: string;
  name?: string;
  name_bn?: string;
  price?: string | null;
  stock?: number | null;
  in_stock?: boolean | null;
};

type SourceDict = {
  document_title?: string;
  page?: number | null;
  passage?: string;
};

export type AppProps = {
  apiBase: string;
  widgetKey: string;
  config: WidgetConfig;
  language: WidgetLanguage;
  demo: string;
  container: HTMLElement;
  minimizedRef: { current: boolean };
  onMinimize: () => void;
  onUnread: () => void;
};

function messageLang(message: StoredMessage): string {
  if (message.language === "banglish" || message.language === "bn") return "bn";
  return "en";
}

function ThumbIcon({ up }: { up: boolean }) {
  return (
    <svg
      aria-hidden="true"
      width="16"
      height="16"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {up ? (
        <path d="M7 10v11H4a1 1 0 0 1-1-1v-9a1 1 0 0 1 1-1h3Zm0 0 4-7a2 2 0 0 1 2 2v4h5.5a2 2 0 0 1 2 2.3l-1.1 6.5a2 2 0 0 1-2 1.7H7" />
      ) : (
        <path d="M17 14V3h3a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1h-3Zm0 0-4 7a2 2 0 0 1-2-2v-4H5.5a2 2 0 0 1-2-2.3l1.1-6.5a2 2 0 0 1 2-1.7H17" />
      )}
    </svg>
  );
}

function CsatPrompt({
  language,
  onSubmit,
}: {
  language: WidgetLanguage;
  onSubmit: (score: number, comment: string) => Promise<{ ok: boolean; error: string }>;
}) {
  const [score, setScore] = useState<number | null>(null);
  const [comment, setComment] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (!score) return;
    setSubmitting(true);
    setError("");
    const result = await onSubmit(score, comment);
    if (!result.ok) {
      setError(result.error === "rate" ? t("rateLimited", language) : t("sendFailed", language));
    }
    setSubmitting(false);
  };
  return (
    <form className="asc-csat" onSubmit={submit}>
      <div role="radiogroup" aria-label={t("csatTitle", language)}>
        <p className="asc-card-title" style={{ marginBottom: 6 }}>
          {t("csatTitle", language)}
        </p>
        <fieldset>
          <legend className="asc-sr">{t("csatTitle", language)}</legend>
          {[1, 2, 3, 4, 5].map((value) => (
            <label key={value}>
              <input
                type="radio"
                name="asc-csat-score"
                value={value}
                checked={score === value}
                onChange={() => setScore(value)}
                disabled={submitting}
              />
              <span aria-hidden="true">{value}</span>
              <span className="asc-sr">{String(value)}</span>
            </label>
          ))}
        </fieldset>
      </div>
      <label className="asc-field">
        {t("csatComment", language)}
        <textarea
          value={comment}
          disabled={submitting}
          onChange={(event) => setComment(event.target.value)}
        />
      </label>
      {error ? (
        <p className="asc-error" role="alert">
          {error}
        </p>
      ) : null}
      <button className="asc-btn" type="submit" disabled={!score || submitting}>
        {t("csatSubmit", language)}
      </button>
    </form>
  );
}

export default function App({
  apiBase,
  widgetKey,
  config,
  language: initialLanguage,
  demo,
  container,
  minimizedRef,
  onMinimize,
  onUnread,
}: AppProps) {
  const [language, setLanguage] = useState<WidgetLanguage>(
    initialLanguage === "bn" || demo === "order-bn" ? "bn" : "en",
  );
  const session = useChatSession({
    apiBase,
    widgetKey,
    config,
    language,
    demo,
    minimizedRef,
    onUnread,
  });
  const {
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
  } = session;

  const [input, setInput] = useState("");
  const [menuOpen, setMenuOpen] = useState(false);
  const [openSource, setOpenSource] = useState<string | null>(null);
  const [outsideDismissed, setOutsideDismissed] = useState(false);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    document.documentElement.lang = document.documentElement.lang || "en";
    const wrapper = container.parentElement;
    if (wrapper) wrapper.setAttribute("lang", language);
    try {
      localStorage.setItem("asc.lang", language);
    } catch {
      // ignore storage failures
    }
  }, [container, language]);

  useEffect(() => {
    inputRef.current?.focus();
  }, []);

  useEffect(() => {
    try {
      endRef.current?.scrollIntoView({ block: "end" });
    } catch {
      // jsdom without scrollIntoView
    }
  }, [messages.length, sending, csatRequested]);

  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        if (menuOpen) {
          setMenuOpen(false);
        } else {
          onMinimize();
        }
        return;
      }
      if (event.key === "Tab") {
        const focusable = Array.from(
          container.querySelectorAll<HTMLElement>(
            'button:not([disabled]), textarea:not([disabled]), input:not([disabled]), a[href], [tabindex]:not([tabindex="-1"])',
          ),
        ).filter((element) => element.offsetParent !== null || element.tagName === "INPUT");
        if (focusable.length === 0) return;
        const first = focusable[0];
        const last = focusable[focusable.length - 1];
        const active = document.activeElement;
        if (event.shiftKey && active === first) {
          event.preventDefault();
          last.focus();
        } else if (!event.shiftKey && active === last) {
          event.preventDefault();
          first.focus();
        }
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [container, menuOpen, onMinimize]);

  const handleSend = useCallback(
    async (text: string) => {
      const cleaned = text.trim();
      if (!cleaned) return;
      setInput("");
      setMenuOpen(false);
      const ok = await sendMessage(cleaned);
      if (!ok) {
        // keep the failed text available for retry; hook exposes retry banner
        setInput("");
      }
    },
    [sendMessage],
  );

  const sendHumanRequest = () => {
    setMenuOpen(false);
    void handleSend(t("humanRequestMessage", language));
  };

  const statusText =
    conversationStatus === "with_human"
      ? t("withHuman", language)
      : !config.is_open
        ? t("outsideHours", language)
        : t("online", language);
  const statusOffline = conversationStatus !== "with_human" && !config.is_open;
  const suggestions = config.suggested_questions[language] ?? config.suggested_questions.en;
  const businessInitial = (config.business.name || t("title", language)).trim().charAt(0).toUpperCase();

  return (
    <div className="asc-window" data-position={config.launcher_position} lang={language}>
      <header className="asc-header">
        <span className="asc-avatar" aria-hidden="true">
          {config.business.logo_url ? <img src={config.business.logo_url} alt="" /> : businessInitial}
        </span>
        <div className="asc-header-meta">
          <h1 className="asc-title">{config.business.name || t("title", language)}</h1>
          <div className="asc-status">
            <span className="asc-dot" data-offline={statusOffline ? "true" : "false"} aria-hidden="true" />
            <span>{statusText}</span>
          </div>
        </div>
        <button
          type="button"
          className="asc-icon-btn asc-lang-btn"
          aria-label={`${language === "en" ? "বাংলা" : "EN"} — Switch language`}
          onClick={() => setLanguage((previous) => (previous === "en" ? "bn" : "en"))}
        >
          {language === "en" ? "বাংলা" : "EN"}
        </button>
        <button
          type="button"
          className="asc-icon-btn"
          aria-label={t("openMenu", language)}
          aria-haspopup="menu"
          aria-expanded={menuOpen}
          onClick={() => setMenuOpen((value) => !value)}
        >
          <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="currentColor">
            <circle cx="12" cy="5" r="1.8" />
            <circle cx="12" cy="12" r="1.8" />
            <circle cx="12" cy="19" r="1.8" />
          </svg>
        </button>
        {menuOpen ? (
          <div className="asc-menu" role="menu">
            <button type="button" role="menuitem" onClick={sendHumanRequest}>
              {t("talkToHuman", language)}
            </button>
            <button type="button" role="menuitem" onClick={startOver}>
              {t("startOver", language)}
            </button>
            <button
              type="button"
              role="menuitem"
              onClick={() => {
                setMenuOpen(false);
                onMinimize();
              }}
            >
              {t("minimize", language)}
            </button>
          </div>
        ) : null}
      </header>

      <div
        className="asc-messages"
        role="log"
        aria-live="polite"
        aria-relevant="additions"
        aria-label={t("title", language)}
        tabIndex={0}
      >
        {messages.length === 0 ? (
          <div className="asc-empty">
            <h2>{config.greeting[language] || t("greetingFallback", language)}</h2>
            <p className="asc-product-meta" style={{ margin: 0 }}>
              {t("suggestionTitle", language)}
            </p>
            <div className="asc-suggestions">
              {suggestions.slice(0, 3).map((question) => (
                <button
                  key={question}
                  type="button"
                  className="asc-chip"
                  onClick={() => void handleSend(question)}
                >
                  {question}
                </button>
              ))}
            </div>
          </div>
        ) : null}

        {messages.map((message) => {
          const isCustomer = message.role === "customer";
          const senderLabel =
            message.sender_name ||
            (message.role === "agent"
              ? t("agent", language)
              : message.role === "bot"
                ? t("title", language)
                : t("you", language));
          return (
            <div
              key={message.id}
              className="asc-msg"
              data-role={message.role}
              data-pending={message.pending ? "true" : "false"}
            >
              {!isCustomer ? (
                <span className="asc-msg-label">{senderLabel}</span>
              ) : null}
              <div className="asc-msg-body">
                {!isCustomer ? (
                  <span className="asc-bot-avatar" aria-hidden="true">
                    {(senderLabel || "A").charAt(0).toUpperCase()}
                  </span>
                ) : null}
                <div>
                  <div className="asc-msg-content" lang={messageLang(message)}>
                    {isCustomer ? message.content : <MarkdownLite text={message.content} />}
                  </div>
                  {!isCustomer && Array.isArray(message.ui)
                    ? message.ui.map((rawBlock, index) => {
                        const block = rawBlock as Record<string, unknown> & { type?: string };
                        if (block.type === "order_card") {
                          return (
                            <OrderCard
                              key={`order-${index}`}
                              block={block as unknown as OrderCardBlock}
                              language={language}
                            />
                          );
                        }
                        if (block.type === "product_cards") {
                          const items = (block.items as ProductItem[] | undefined) ?? [];
                          return (
                            <div className="asc-products" key={`products-${index}`}>
                              {items.map((product) => {
                                const name =
                                  language === "bn" && product.name_bn
                                    ? product.name_bn
                                    : product.name || product.ref || "";
                                const inStock =
                                  product.in_stock ?? (product.stock != null ? product.stock > 0 : true);
                                return (
                                  <div className="asc-product" key={product.ref ?? name}>
                                    <div>
                                      <div className="asc-product-name">{name}</div>
                                      {product.price ? (
                                        <div className="asc-product-meta asc-nums">{product.price}</div>
                                      ) : null}
                                    </div>
                                    <span
                                      className="asc-chip-badge"
                                      data-warn={inStock ? "false" : "true"}
                                    >
                                      {inStock
                                        ? `${t("inStock", language)}${
                                            product.stock != null
                                              ? ` · ${product.stock} ${t("stockLeft", language)}`
                                              : ""
                                          }`
                                        : t("outOfStock", language)}
                                    </span>
                                  </div>
                                );
                              })}
                            </div>
                          );
                        }
                        if (block.type === "verification_form") {
                          return (
                            <VerificationForm
                              key={`verify-${index}`}
                              orderRef={typeof block.order_ref === "string" ? block.order_ref : ""}
                              language={language}
                              sending={sending}
                              onSubmit={(text) => void handleSend(text)}
                            />
                          );
                        }
                        if (block.type === "quick_replies") {
                          const items = Array.isArray(block.items)
                            ? (block.items as string[]).filter((item) => typeof item === "string")
                            : [];
                          if (!items.length) return null;
                          return (
                            <div className="asc-suggestions" key={`quick-${index}`} style={{ marginTop: 6 }}>
                              {items.map((item) => (
                                <button
                                  key={item}
                                  type="button"
                                  className="asc-chip"
                                  disabled={sending}
                                  onClick={() => void handleSend(item)}
                                >
                                  {item}
                                </button>
                              ))}
                            </div>
                          );
                        }
                        return null;
                      })
                    : null}

                  {!isCustomer && Array.isArray(message.sources) && message.sources.length > 0 ? (
                    <div className="asc-sources">
                      {(message.sources as SourceDict[]).map((source, index) => {
                        const key = `${message.id}-${index}`;
                        const expanded = openSource === key;
                        return (
                          <div key={key}>
                            <button
                              type="button"
                              className="asc-source-btn"
                              aria-expanded={expanded}
                              onClick={() => setOpenSource(expanded ? null : key)}
                            >
                              {`${t("source", language)}: ${source.document_title || ""}${
                                source.page ? ` · ${t("page", language)} ${source.page}` : ""
                              }`}
                            </button>
                            {expanded ? (
                              <div className="asc-source-passage">{source.passage}</div>
                            ) : null}
                          </div>
                        );
                      })}
                    </div>
                  ) : null}

                  {!isCustomer && typeof message.id === "number" ? (
                    <div className="asc-feedback">
                      <button
                        type="button"
                        aria-label={t("feedbackGood", language)}
                        aria-pressed={message.feedback === "up"}
                        disabled={Boolean(message.feedback)}
                        onClick={() => void submitFeedback(message.id as number, "up")}
                      >
                        <ThumbIcon up />
                      </button>
                      <button
                        type="button"
                        aria-label={t("feedbackBad", language)}
                        aria-pressed={message.feedback === "down"}
                        disabled={Boolean(message.feedback)}
                        onClick={() => void submitFeedback(message.id as number, "down")}
                      >
                        <ThumbIcon up={false} />
                      </button>
                      {feedbackThanksIds.includes(message.id as number) ? (
                        <span className="asc-product-meta" role="status">
                          {t("feedbackThanks", language)}
                        </span>
                      ) : null}
                    </div>
                  ) : null}
                </div>
              </div>
            </div>
          );
        })}

        {sending ? (
          <div className="asc-msg" data-role="bot">
            <div className="asc-typing" role="status" aria-label={t("typing", language)}>
              <i />
              <i />
              <i />
            </div>
          </div>
        ) : null}

        {csatSubmitted ? (
          <div className="asc-csat" role="status">
            {t("csatThanks", language)}
          </div>
        ) : csatRequested && sessionId ? (
          <CsatPrompt language={language} onSubmit={submitCsat} />
        ) : null}
        <div ref={endRef} />
      </div>

      <div className="asc-banners">
        {!config.is_open && !outsideDismissed ? (
          <div className="asc-banner" data-kind="info" role="status">
            <span>{config.outside_hours_message[language]}</span>
            <button type="button" onClick={() => setOutsideDismissed(true)}>
              {t("dismiss", language)}
            </button>
          </div>
        ) : null}
        {teammateJoined && !teammateDismissed ? (
          <div className="asc-banner" data-kind="info" role="status">
            <span>{t("teammateJoined", language)}</span>
            <button type="button" onClick={() => setTeammateDismissed(true)}>
              {t("dismiss", language)}
            </button>
          </div>
        ) : null}
        {connectionLost && retryText ? (
          <div className="asc-banner" data-kind="error" role="alert">
            <span>{t("connectionLost", language)}</span>
            <button type="button" onClick={() => void retrySend()} disabled={sending}>
              {t("retry", language)}
            </button>
          </div>
        ) : null}
        {rateLimited ? (
          <div className="asc-banner" data-kind="error" role="alert">
            <span>{t("rateLimited", language)}</span>
          </div>
        ) : null}
        {sessionExpired ? (
          <div className="asc-banner" data-kind="error" role="alert">
            <span>{t("sessionExpired", language)}</span>
            <button type="button" onClick={startNewChat}>
              {t("newChat", language)}
            </button>
          </div>
        ) : null}
      </div>

      <form
        className="asc-composer"
        onSubmit={(event) => {
          event.preventDefault();
          void handleSend(input);
        }}
      >
        <label className="asc-sr" htmlFor="asc-composer-input">
          {t("composerPlaceholder", language)}
        </label>
        <textarea
          id="asc-composer-input"
          ref={inputRef}
          value={input}
          placeholder={t("composerPlaceholder", language)}
          aria-label={t("composerPlaceholder", language)}
          rows={1}
          onChange={(event) => setInput(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              if (input.trim() && !sending) void handleSend(input);
            }
          }}
        />
        <button
          type="submit"
          className="asc-btn"
          aria-label={t("send", language)}
          disabled={!input.trim() || sending}
        >
          <svg
            aria-hidden="true"
            width="18"
            height="18"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.75"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="m22 2-7 20-4-9-9-4Z" />
            <path d="M22 2 11 13" />
          </svg>
        </button>
      </form>
      {config.powered_by ? (
        <div className="asc-footer">{t("poweredBy", language)}</div>
      ) : null}
    </div>
  );
}
