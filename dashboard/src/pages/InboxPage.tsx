import { useEffect, useMemo, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { Check, RefreshCw, Send, User } from "lucide-react";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  Label,
  Modal,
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

  return (
    <section className="mx-auto max-w-[1400px]">
      <h1 className="mb-4 text-2xl font-semibold text-ink">{t("inbox")}</h1>
      <div className="grid gap-4 lg:grid-cols-[280px_minmax(0,1fr)_340px]">
        <Card className="flex flex-col gap-3 p-4" aria-labelledby="ticket-list-title">
          <h2 id="ticket-list-title" className="text-sm font-semibold text-ink">
            {t("ticketList")}
          </h2>
          <div>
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
              onChange={(event) => setSearch(event.target.value)}
            />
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
          {ticketsQuery.isLoading ? (
            <div className="space-y-2">
              <Skeleton className="h-16 w-full" />
              <Skeleton className="h-16 w-full" />
              <Skeleton className="h-16 w-full" />
            </div>
          ) : ticketsQuery.isError ? (
            <div role="alert" className="space-y-2 text-sm text-danger">
              <p>{t("loadFailed")}</p>
              <Button size="sm" variant="outline" onClick={() => void ticketsQuery.refetch()}>
                <RefreshCw aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
                {t("retry")}
              </Button>
            </div>
          ) : tickets.length === 0 ? (
            <EmptyState title={t("inboxEmptyTitle")} description={t("inboxEmptyBody")} />
          ) : (
            <ul className="space-y-1">
              {tickets.map((ticket) => (
                <li key={ticket.id}>
                  <button
                    type="button"
                    onClick={() => setSelectedId(ticket.id)}
                    aria-current={selectedId === ticket.id ? "true" : undefined}
                    className={`w-full rounded-control border px-3 py-2 text-left transition-colors duration-fast ${
                      selectedId === ticket.id
                        ? "border-primary bg-primary-soft"
                        : "border-line bg-surface hover:border-ink-muted"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="nums text-xs text-ink-muted">#{ticket.id}</span>
                      <Badge variant={ticket.priority === "high" ? "warning" : "outline"}>
                        {ticket.priority}
                      </Badge>
                    </div>
                    <p className="mt-1 line-clamp-2 text-sm text-ink">
                      {ticket.last_customer_message || "—"}
                    </p>
                    <p className="mt-1 text-xs text-ink-muted">{ticket.status}</p>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card className="flex min-h-[28rem] flex-col p-4" aria-labelledby="thread-title">
          <div className="mb-3 flex items-center justify-between gap-2">
            <h2 id="thread-title" className="text-sm font-semibold text-ink">
              {selectedTicket ? `#${selectedTicket.id} · ${selectedTicket.reason}` : t("inbox")}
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
            <div className="space-y-3">
              <Skeleton className="h-14 w-2/3" />
              <Skeleton className="ml-auto h-14 w-2/3" />
            </div>
          ) : ticketQuery.isError ? (
            <div role="alert" className="space-y-2 text-sm text-danger">
              <p>{t("loadFailed")}</p>
              <Button size="sm" variant="outline" onClick={() => void ticketQuery.refetch()}>
                {t("retry")}
              </Button>
            </div>
          ) : !selectedTicket || !detail ? (
            <div className="flex flex-1 items-center justify-center">
              <EmptyState title={t("emptyThread")} />
            </div>
          ) : (
            <>
              <div className="flex-1 space-y-3 overflow-y-auto" role="log" aria-live="polite">
                {detail.conversation_messages.map((message) => {
                  if (message.role === "customer") {
                    return (
                      <div key={message.id} className="flex justify-end">
                        <div
                          lang={message.language === "bn" ? "bn" : "en"}
                          className="max-w-[82%] rounded-card bg-primary px-4 py-2 text-primary-ink"
                        >
                          {message.content}
                        </div>
                      </div>
                    );
                  }
                  if (message.role === "agent") {
                    return (
                      <div key={message.id} className="flex items-start gap-2">
                        <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-primary-soft text-xs font-semibold text-primary">
                          {(message.sender_name || "A").slice(0, 1)}
                        </span>
                        <div className="max-w-[82%]">
                          <p className="mb-1 text-xs font-medium text-ink-muted">
                            {message.sender_name || t("agent")}
                          </p>
                          <div className="rounded-card border border-line bg-surface px-4 py-2 text-ink">
                            {message.content}
                          </div>
                        </div>
                      </div>
                    );
                  }
                  const isSelected = selectedBotMessage?.id === message.id;
                  return (
                    <div key={message.id} className="flex">
                      <button
                        type="button"
                        onClick={() => setSelectedBotMessage(message)}
                        aria-pressed={isSelected}
                        className={`max-w-[82%] rounded-card border px-4 py-2 text-left text-ink transition-colors duration-fast ${
                          isSelected
                            ? "border-primary bg-primary-soft"
                            : "border-line bg-surface hover:border-ink-muted"
                        }`}
                      >
                        <span lang={message.language === "bn" ? "bn" : "en"}>{message.content}</span>
                        {message.sources.length > 0 ? (
                          <span className="mt-1 block text-xs text-primary">
                            {t("source")}: {message.sources[0].document_title}
                          </span>
                        ) : null}
                      </button>
                    </div>
                  );
                })}
              </div>

              <form
                className="mt-3 border-t border-line pt-3"
                onSubmit={(event) => {
                  event.preventDefault();
                  if (reply.trim() && !isClosed) replyMutation.mutate(reply.trim());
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
                  onChange={(event) => setReply(event.target.value)}
                  onKeyDown={(event) => {
                    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
                      event.preventDefault();
                      if (reply.trim() && !isClosed) replyMutation.mutate(reply.trim());
                    }
                  }}
                />
                <div className="mt-2 flex justify-end">
                  <Button type="submit" disabled={isClosed || !reply.trim()} loading={replyMutation.isPending}>
                    <Send aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
                    {t("send")}
                  </Button>
                </div>
              </form>
            </>
          )}
        </Card>

        <div className="space-y-4">
          {selectedMessageForPanel ? (
            <ProvenancePanel
              message={selectedMessageForPanel}
              onFix={() => {
                if (selectedBotMessage) openFixDialog(selectedBotMessage);
              }}
            />
          ) : null}
          <Card className="p-4">
            <h2 className="mb-3 text-sm font-semibold text-ink">{t("ticketDetails")}</h2>
            {selectedTicket ? (
              <dl className="space-y-2 text-sm">
                <div className="flex justify-between gap-2">
                  <dt className="text-ink-muted">{t("reason")}</dt>
                  <dd className="font-medium text-ink">{selectedTicket.reason}</dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt className="text-ink-muted">{t("priority")}</dt>
                  <dd className="font-medium text-ink">{selectedTicket.priority}</dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt className="text-ink-muted">{t("assignee")}</dt>
                  <dd className="flex items-center gap-1 font-medium text-ink">
                    <User aria-hidden="true" className="h-4 w-4 text-ink-muted" strokeWidth={1.75} />
                    {selectedTicket.assignee?.full_name ?? t("unassigned")}
                  </dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt className="text-ink-muted">{t("customer")}</dt>
                  <dd className="font-medium text-ink">{t("customer")}</dd>
                </div>
              </dl>
            ) : (
              <p className="text-sm text-ink-muted">{t("emptyThread")}</p>
            )}
          </Card>
          {selectedMessageForPanel ? (
            <p className="text-xs text-ink-muted">{t("answerProvenance")}</p>
          ) : null}
        </div>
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
            <Button
              loading={resolveMutation.isPending}
              onClick={() => resolveMutation.mutate()}
            >
              {t("confirm")}
            </Button>
          </>
        }
      >
        <p className="text-md text-ink-muted">{t("resolveConfirmBody")}</p>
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
        <div className="space-y-3">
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
      </Modal>

      <Modal open={shortcutsOpen} onClose={() => setShortcutsOpen(false)} title={t("shortcutsTitle")}>
        <ul className="space-y-2 text-md text-ink">
          {SHORTCUTS.map((key) => (
            <li key={key} className="rounded-control border border-line bg-canvas px-3 py-2">
              {t(key)}
            </li>
          ))}
        </ul>
      </Modal>
    </section>
  );
}
