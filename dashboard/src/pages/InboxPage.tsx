import { useEffect, useMemo, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { Check, RefreshCw, Send, User } from "lucide-react";
import {
  Badge,
  Button,
  EmptyState,
  Input,
  Kbd,
  Label,
  Modal,
  PageHeader,
  SegmentedControl,
  Skeleton,
  Textarea,
} from "@asc/design";
import { apiFetch, type Paginated } from "@/lib/api";
import { useBusinessId } from "@/lib/business";
import ProvenancePanel, {
  type ProvenanceSource,
  type SelectedBotMessage,
} from "@/components/ProvenancePanel";

type Ticket = {
  id: number;
  reason: string;
  priority: string;
  status: string;
  assignee: { id: number; full_name: string; email: string } | null;
  conversation: { id: string; status: string; language: string };
  last_customer_message: string;
  created_at: string;
  updated_at: string;
  resolved_at: string | null;
};

type TicketMessage = {
  id: number;
  sender: { id: number; full_name: string; email: string } | null;
  body: string;
  created_at: string;
};

type ChatMessage = {
  id: number;
  role: "customer" | "bot" | "agent" | "system";
  content: string;
  language: string;
  created_at: string;
  sources: ProvenanceSource[];
  confidence: number | null;
  needs_human: boolean;
  ui: unknown[];
  feedback: string;
  sender_name: string;
};

type TicketDetail = Ticket & {
  messages: TicketMessage[];
  conversation_messages: ChatMessage[];
};

type StatusFilter = "all" | "open" | "assigned" | "resolved";

const SHORTCUTS = [
  "shortcutMove",
  "shortcutReply",
  "shortcutResolve",
  "shortcutSearch",
  "shortcutHelp",
  "shortcutsClose",
];

export default function InboxPage() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const businessId = useBusinessId();
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");
  const [search, setSearch] = useState("");
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [reply, setReply] = useState("");
  const [selectedBotMessage, setSelectedBotMessage] = useState<ChatMessage | null>(null);
  const [fixQuestion, setFixQuestion] = useState<string | null>(null);
  const [fixForm, setFixForm] = useState({ questionEn: "", questionBn: "", answerEn: "", answerBn: "" });
  const [resolveOpen, setResolveOpen] = useState(false);
  const [shortcutsOpen, setShortcutsOpen] = useState(false);
  const searchRef = useRef<HTMLInputElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const params = new URLSearchParams();
  if (statusFilter !== "all") params.set("status", statusFilter);
  if (search.trim()) params.set("search", search.trim());
  const queryString = params.toString();

  const ticketsQuery = useQuery({
    queryKey: ["tickets", businessId, statusFilter, search.trim()],
    queryFn: () =>
      apiFetch<Paginated<Ticket>>(`/api/v1/dashboard/tickets/${queryString ? `?${queryString}` : ""}`, {
        businessId,
      }),
    enabled: Boolean(businessId),
  });

  const tickets = useMemo(() => ticketsQuery.data?.results ?? [], [ticketsQuery.data]);

  useEffect(() => {
    if (!selectedId && tickets.length > 0) setSelectedId(tickets[0].id);
  }, [tickets, selectedId]);

  useEffect(() => {
    setSelectedBotMessage(null);
    setReply("");
  }, [selectedId]);

  const ticketQuery = useQuery({
    queryKey: ["ticket", businessId, selectedId],
    queryFn: () => apiFetch<TicketDetail>(`/api/v1/dashboard/tickets/${selectedId}/`, { businessId }),
    enabled: Boolean(businessId && selectedId),
    refetchInterval: 5000,
  });

  const detail = ticketQuery.data;
  const selectedTicket = tickets.find((ticket) => ticket.id === selectedId) ?? detail ?? null;
  const isClosed = selectedTicket ? ["resolved", "closed"].includes(selectedTicket.status) : false;

  const replyMutation = useMutation({
    mutationFn: (body: string) =>
      apiFetch(`/api/v1/dashboard/tickets/${selectedId}/messages/`, {
        method: "POST",
        body: { body },
        businessId,
      }),
    onSuccess: () => {
      setReply("");
      void queryClient.invalidateQueries({ queryKey: ["ticket", businessId, selectedId] });
      void queryClient.invalidateQueries({ queryKey: ["tickets", businessId] });
    },
    onError: () => toast.error(t("errorTitle")),
  });

  const resolveMutation = useMutation({
    mutationFn: () =>
      apiFetch(`/api/v1/dashboard/tickets/${selectedId}/resolve/`, { method: "POST", businessId }),
    onSuccess: () => {
      setResolveOpen(false);
      toast.success(t("resolved"));
      void queryClient.invalidateQueries({ queryKey: ["ticket", businessId, selectedId] });
      void queryClient.invalidateQueries({ queryKey: ["tickets", businessId] });
    },
  });

  const faqMutation = useMutation({
    mutationFn: () =>
      apiFetch("/api/v1/dashboard/faqs/", {
        method: "POST",
        body: {
          question_en: fixForm.questionEn,
          question_bn: fixForm.questionBn,
          answer_en: fixForm.answerEn,
          answer_bn: fixForm.answerBn,
        },
        businessId,
      }),
    onSuccess: () => {
      toast.success(t("published"));
      setFixQuestion(null);
      void queryClient.invalidateQueries({ queryKey: ["knowledge-gaps", businessId] });
    },
    onError: () => toast.error(t("errorTitle")),
  });

  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      const typing =
        !!target &&
        (["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName) || target.isContentEditable);
      if (typing) return;
      const key = event.key.toLowerCase();
      if (event.key === "?") {
        event.preventDefault();
        setShortcutsOpen(true);
      } else if (event.key === "/") {
        event.preventDefault();
        searchRef.current?.focus();
      } else if (key === "j" || key === "k") {
        if (tickets.length === 0) return;
        event.preventDefault();
        setSelectedId((previous) => {
          const index = tickets.findIndex((ticket) => ticket.id === previous);
          const nextIndex = key === "j" ? Math.min(tickets.length - 1, index + 1) : Math.max(0, index - 1);
          return tickets[nextIndex]?.id ?? previous;
        });
      } else if (key === "r") {
        if (selectedTicket && !isClosed) {
          event.preventDefault();
          textareaRef.current?.focus();
        }
      } else if (key === "e") {
        if (selectedTicket && !isClosed) {
          event.preventDefault();
          setResolveOpen(true);
        }
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [tickets, selectedTicket, isClosed]);

  const openFixDialog = (message: ChatMessage) => {
    const messages = detail?.conversation_messages ?? [];
    const index = messages.findIndex((item) => item.id === message.id);
    const previousCustomer = [...messages.slice(0, index)].reverse().find((item) => item.role === "customer");
    const question = previousCustomer?.content ?? "";
    setFixQuestion(question);
    setFixForm({ questionEn: question, questionBn: "", answerEn: "", answerBn: "" });
  };

  const selectedMessageForPanel: SelectedBotMessage | null = selectedBotMessage
    ? {
        id: selectedBotMessage.id,
        content: selectedBotMessage.content,
        sources: selectedBotMessage.sources,
        confidence: selectedBotMessage.confidence,
      }
    : null;

  const submitReply = () => {
    if (reply.trim() && !isClosed) replyMutation.mutate(reply.trim());
  };

  return (
    <section className="mx-auto max-w-[1500px] space-y-5">
      <PageHeader
        meta={
          <>
            <span className="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden="true" />
            <span>{t("ticketList")}</span>
            <span className="nums">· {tickets.length}</span>
          </>
        }
        title={t("inbox")}
        actions={
          <button
            type="button"
            onClick={() => setShortcutsOpen(true)}
            className="hidden items-center gap-2 rounded-control border border-line bg-surface px-3 py-2 text-xs text-ink-muted transition-colors duration-fast hover:border-line-strong hover:text-ink md:inline-flex"
          >
            <Kbd>J</Kbd>
            <Kbd>K</Kbd>
            <Kbd>R</Kbd>
            <Kbd>E</Kbd>
            <span className="ml-1">{t("shortcutsTitle")}</span>
          </button>
        }
      />

      <div className="grid gap-4 lg:grid-cols-[300px_minmax(0,1fr)_340px]">
        <section
          className="flex flex-col rounded-card border border-line bg-surface lg:min-h-[30rem]"
          aria-labelledby="ticket-list-title"
        >
          <div className="space-y-3 border-b border-line p-4">
            <div className="flex items-center justify-between gap-2">
              <h2 id="ticket-list-title" className="font-display text-base font-semibold text-ink">
                {t("ticketList")}
              </h2>
              <span className="nums font-mono text-[11px] text-ink-muted">{tickets.length}</span>
            </div>
            <div className="relative">
              <Label htmlFor="ticket-search" className="sr-only">
                {t("searchTickets")}
              </Label>
              <Input
                id="ticket-search"
                ref={searchRef}
                type="search"
                placeholder={t("searchTickets")}
                aria-label={t("searchTickets")}
                value={search}
                className="min-h-10 bg-canvas pl-8 text-sm"
                onChange={(event) => setSearch(event.target.value)}
              />
              <span
                aria-hidden="true"
                className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 font-mono text-xs text-ink-muted"
              >
                /
              </span>
            </div>
            <SegmentedControl<StatusFilter>
              ariaLabel={t("ticketList")}
              value={statusFilter}
              onChange={setStatusFilter}
              options={[
                { value: "all", label: t("allStatuses") },
                { value: "open", label: t("open") },
                { value: "assigned", label: t("assigned") },
                { value: "resolved", label: t("resolved") },
              ]}
            />
          </div>

          <div className="flex-1 overflow-y-auto">
            {ticketsQuery.isLoading ? (
              <div className="space-y-2 p-4">
                <Skeleton className="h-16 w-full" />
                <Skeleton className="h-16 w-full" />
                <Skeleton className="h-16 w-full" />
              </div>
            ) : ticketsQuery.isError ? (
              <div role="alert" className="space-y-2 p-4 text-sm text-danger">
                <p>{t("loadFailed")}</p>
                <Button size="sm" variant="outline" onClick={() => void ticketsQuery.refetch()}>
                  <RefreshCw aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
                  {t("retry")}
                </Button>
              </div>
            ) : tickets.length === 0 ? (
              <div className="p-4">
                <EmptyState title={t("inboxEmptyTitle")} description={t("inboxEmptyBody")} />
              </div>
            ) : (
              <ul>
                {tickets.map((ticket) => {
                  const active = selectedId === ticket.id;
                  return (
                    <li key={ticket.id} className="border-b border-line last:border-b-0">
                      <button
                        type="button"
                        onClick={() => setSelectedId(ticket.id)}
                        aria-current={active ? "true" : undefined}
                        className={`w-full border-l-2 px-4 py-3.5 text-left transition-colors duration-fast ${
                          active
                            ? "border-l-accent bg-canvas"
                            : "border-l-transparent hover:bg-canvas"
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="nums font-mono text-[11px] text-ink-muted">#{ticket.id}</span>
                          <Badge variant={ticket.priority === "high" ? "warning" : "outline"}>
                            {ticket.priority}
                          </Badge>
                        </div>
                        <p
                          lang={ticket.conversation.language === "bn" ? "bn" : "en"}
                          className="mt-1.5 line-clamp-2 text-sm leading-snug text-ink"
                        >
                          {ticket.last_customer_message || "—"}
                        </p>
                        <p className="mt-1.5 font-mono text-[10px] text-ink-muted">{ticket.status}</p>
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>
        </section>

        <section
          className="flex min-h-[30rem] flex-col rounded-card border border-line bg-surface"
          aria-labelledby="thread-title"
        >
          <div className="flex min-h-14 items-center justify-between gap-2 border-b border-line px-4">
            <h2 id="thread-title" className="truncate font-display text-base font-semibold text-ink">
              {selectedTicket ? (
                <>
                  <span className="nums">#{selectedTicket.id}</span>
                  <span className="mx-2 text-ink-muted">/</span>
                  <span className="font-sans text-sm font-normal text-ink-muted">{selectedTicket.reason}</span>
                </>
              ) : (
                t("inbox")
              )}
            </h2>
            {selectedTicket && !isClosed ? (
              <Button
                variant="outline"
                size="sm"
                onClick={() => setResolveOpen(true)}
                aria-label={t("resolve")}
              >
                <Check aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
                {t("resolve")}
              </Button>
            ) : null}
          </div>

          {ticketQuery.isLoading && selectedId ? (
            <div className="space-y-3 p-4">
              <Skeleton className="h-14 w-2/3" />
              <Skeleton className="ml-auto h-14 w-2/3" />
            </div>
          ) : ticketQuery.isError ? (
            <div role="alert" className="space-y-2 p-4 text-sm text-danger">
              <p>{t("loadFailed")}</p>
              <Button size="sm" variant="outline" onClick={() => void ticketQuery.refetch()}>
                {t("retry")}
              </Button>
            </div>
          ) : !selectedTicket || !detail ? (
            <div className="flex flex-1 items-center justify-center p-6">
              <EmptyState title={t("emptyThread")} />
            </div>
          ) : (
            <>
              <div
                className="flex-1 space-y-4 overflow-y-auto bg-canvas p-4"
                role="log"
                aria-live="polite"
              >
                {detail.conversation_messages.map((message) => {
                  if (message.role === "customer") {
                    return (
                      <div key={message.id} className="flex justify-end">
                        <div
                          lang={message.language === "bn" ? "bn" : "en"}
                          className="max-w-[80%] rounded-[14px] rounded-br-[4px] bg-ink px-4 py-2.5 text-sm leading-relaxed text-canvas"
                        >
                          {message.content}
                        </div>
                      </div>
                    );
                  }
                  if (message.role === "agent") {
                    return (
                      <div key={message.id} className="flex items-start gap-2.5">
                        <span className="mt-4 flex h-7 w-7 shrink-0 items-center justify-center rounded-control border border-line bg-surface font-mono text-[10px] font-semibold text-primary">
                          {(message.sender_name || "A").slice(0, 1)}
                        </span>
                        <div className="max-w-[80%]">
                          <p className="mb-1 font-mono text-[10px] text-ink-muted">
                            {message.sender_name || t("agent")}
                          </p>
                          <div className="rounded-[14px] rounded-tl-[4px] border border-line bg-surface px-4 py-2.5 text-sm leading-relaxed text-ink">
                            {message.content}
                          </div>
                        </div>
                      </div>
                    );
                  }
                  const isSelected = selectedBotMessage?.id === message.id;
                  return (
                    <div key={message.id} className="flex items-start gap-2.5">
                      <span
                        aria-hidden="true"
                        className="mt-4 flex h-7 w-7 shrink-0 items-center justify-center rounded-control bg-primary-soft font-mono text-[10px] font-semibold text-primary"
                      >
                        AI
                      </span>
                      <div className="max-w-[82%]">
                        <p className="mb-1 font-mono text-[10px] text-ink-muted">BOT · ANSWER</p>
                        <button
                          type="button"
                          onClick={() => setSelectedBotMessage(message)}
                          aria-pressed={isSelected}
                          className={`rounded-[14px] rounded-tl-[4px] border px-4 py-2.5 text-left text-sm leading-relaxed text-ink transition-[border-color,box-shadow,background-color] duration-fast ${
                            isSelected
                              ? "border-ink bg-surface shadow-elev1"
                              : "border-line bg-surface hover:border-line-strong"
                          }`}
                        >
                          <span lang={message.language === "bn" ? "bn" : "en"}>{message.content}</span>
                          {message.sources.length > 0 ? (
                            <span className="mt-2 flex items-center gap-1.5 border-t border-line pt-2 font-mono text-[10px] text-primary">
                              {t("source")} · {message.sources[0].document_title}
                            </span>
                          ) : null}
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>

              <form
                className="border-t border-line bg-surface p-3"
                onSubmit={(event) => {
                  event.preventDefault();
                  submitReply();
                }}
              >
                <Label htmlFor="reply-box" className="sr-only">
                  {t("replyPlaceholder")}
                </Label>
                <Textarea
                  id="reply-box"
                  ref={textareaRef}
                  value={reply}
                  disabled={isClosed}
                  placeholder={isClosed ? t("resolved") : t("replyPlaceholder")}
                  className="min-h-[72px] bg-canvas text-sm"
                  onChange={(event) => setReply(event.target.value)}
                  onKeyDown={(event) => {
                    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
                      event.preventDefault();
                      submitReply();
                    }
                  }}
                />
                <div className="mt-2.5 flex items-center justify-between gap-3">
                  <span className="hidden font-mono text-[10px] text-ink-muted sm:inline">
                    Ctrl + Enter
                  </span>
                  <Button type="submit" size="sm" disabled={isClosed || !reply.trim()} loading={replyMutation.isPending}>
                    <Send aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
                    {t("send")}
                  </Button>
                </div>
              </form>
            </>
          )}
        </section>

        <aside className="space-y-4">
          {selectedMessageForPanel ? (
            <ProvenancePanel
              message={selectedMessageForPanel}
              onFix={() => {
                if (selectedBotMessage) openFixDialog(selectedBotMessage);
              }}
            />
          ) : null}
          <section className="rounded-card border border-line bg-surface" aria-labelledby="ticket-details-title">
            <div className="border-b border-line px-4 py-3">
              <h2 id="ticket-details-title" className="font-display text-base font-semibold text-ink">
                {t("ticketDetails")}
              </h2>
            </div>
            {selectedTicket ? (
              <dl className="divide-y divide-line px-4 text-sm">
                <div className="flex items-center justify-between gap-2 py-2.5">
                  <dt className="text-ink-muted">{t("reason")}</dt>
                  <dd className="font-medium text-ink">{selectedTicket.reason}</dd>
                </div>
                <div className="flex items-center justify-between gap-2 py-2.5">
                  <dt className="text-ink-muted">{t("priority")}</dt>
                  <dd className="font-medium text-ink">{selectedTicket.priority}</dd>
                </div>
                <div className="flex items-center justify-between gap-2 py-2.5">
                  <dt className="text-ink-muted">{t("assignee")}</dt>
                  <dd className="flex items-center gap-1.5 font-medium text-ink">
                    <User aria-hidden="true" className="h-3.5 w-3.5 text-ink-muted" strokeWidth={1.75} />
                    {selectedTicket.assignee?.full_name ?? t("unassigned")}
                  </dd>
                </div>
                <div className="flex items-center justify-between gap-2 py-2.5">
                  <dt className="text-ink-muted">{t("customer")}</dt>
                  <dd className="font-medium text-ink">{t("customer")}</dd>
                </div>
              </dl>
            ) : (
              <p className="px-4 py-4 text-sm text-ink-muted">{t("emptyThread")}</p>
            )}
          </section>
          {selectedMessageForPanel ? (
            <p className="px-1 text-xs leading-relaxed text-ink-muted">{t("answerProvenance")}</p>
          ) : null}
        </aside>
      </div>

      <Modal
        open={resolveOpen}
        onClose={() => setResolveOpen(false)}
        title={t("resolveConfirmTitle")}
        footer={
          <>
            <Button variant="outline" onClick={() => setResolveOpen(false)}>
              {t("cancel")}
            </Button>
            <Button loading={resolveMutation.isPending} onClick={() => resolveMutation.mutate()}>
              {t("confirm")}
            </Button>
          </>
        }
      >
        <p className="text-sm leading-relaxed text-ink-muted">{t("resolveConfirmBody")}</p>
      </Modal>

      <Modal
        open={fixQuestion !== null}
        onClose={() => setFixQuestion(null)}
        title={t("fixAnswerTitle")}
        footer={
          <>
            <Button variant="outline" onClick={() => setFixQuestion(null)}>
              {t("cancel")}
            </Button>
            <Button
              loading={faqMutation.isPending}
              disabled={!fixForm.questionEn.trim() && !fixForm.questionBn.trim()}
              onClick={() => faqMutation.mutate()}
            >
              {t("publish")}
            </Button>
          </>
        }
      >
        <div className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <Label htmlFor="fix-question-en">{t("questionEn")}</Label>
              <Input
                id="fix-question-en"
                value={fixForm.questionEn}
                onChange={(event) => setFixForm({ ...fixForm, questionEn: event.target.value })}
              />
            </div>
            <div>
              <Label htmlFor="fix-question-bn">{t("questionBn")}</Label>
              <Input
                id="fix-question-bn"
                lang="bn"
                value={fixForm.questionBn}
                onChange={(event) => setFixForm({ ...fixForm, questionBn: event.target.value })}
              />
            </div>
            <div>
              <Label htmlFor="fix-answer-en">{t("answerEn")}</Label>
              <Textarea
                id="fix-answer-en"
                value={fixForm.answerEn}
                onChange={(event) => setFixForm({ ...fixForm, answerEn: event.target.value })}
              />
            </div>
            <div>
              <Label htmlFor="fix-answer-bn">{t("answerBn")}</Label>
              <Textarea
                id="fix-answer-bn"
                lang="bn"
                value={fixForm.answerBn}
                onChange={(event) => setFixForm({ ...fixForm, answerBn: event.target.value })}
              />
            </div>
          </div>
        </div>
      </Modal>

      <Modal open={shortcutsOpen} onClose={() => setShortcutsOpen(false)} title={t("shortcutsTitle")}>
        <ul className="divide-y divide-line rounded-control border border-line bg-surface text-sm text-ink">
          {SHORTCUTS.map((key) => (
            <li key={key} className="px-3 py-2.5">
              {t(key)}
            </li>
          ))}
        </ul>
      </Modal>
    </section>
  );
}
