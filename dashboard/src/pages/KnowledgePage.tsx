import { useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { FileText, Send, Trash2, Upload } from "lucide-react";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  Label,
  Modal,
  PageHeader,
  SegmentedControl,
  Skeleton,
  Textarea,
} from "@asc/design";
import { apiFetch, type Paginated } from "@/lib/api";
import { useBusinessId } from "@/lib/business";

type Doc = {
  id: number;
  title: string;
  file_type: string;
  status: string;
  progress_stage: string;
  error_message: string;
  page_count: number | null;
  created_at: string;
};

type Faq = {
  id: number;
  question_en: string;
  question_bn: string;
  answer_en: string;
  answer_bn: string;
  is_active: boolean;
};

type Source = { chunk_id: number; document_title: string; page: number | null; passage: string; score: number };
type TestMessage = {
  role: "customer" | "bot";
  content: string;
  sources?: Source[];
  needs_human?: boolean;
  error?: boolean;
};

type TabValue = "documents" | "faqs" | "test";

const ALLOWED_EXTENSIONS = ["pdf", "docx", "txt", "md", "csv"];
const MAX_BYTES = 10 * 1024 * 1024;
const STEP_KEYS = ["uploaded", "reading", "understanding", "ready"] as const;

export function progressStepIndex(status: string, stage: string): number {
  if (status === "failed" || stage === "failed") return -1;
  if (status === "ready" || stage === "ready") return 3;
  if (stage === "understanding") return 2;
  if (status === "processing" || stage === "reading") return 1;
  return 0;
}

export default function KnowledgePage() {
  const { t } = useTranslation();
  const businessId = useBusinessId();
  const [searchParams, setSearchParams] = useSearchParams();
  const tabParam = searchParams.get("tab");
  const tab: TabValue = tabParam === "test" ? "test" : tabParam === "faqs" ? "faqs" : "documents";

  const setTab = (next: TabValue) => {
    const params = new URLSearchParams(searchParams);
    if (next === "documents") params.delete("tab");
    else params.set("tab", next);
    setSearchParams(params, { replace: true });
  };

  return (
    <section className="mx-auto max-w-5xl space-y-6">
      <PageHeader
        meta={
          <>
            <span className="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden="true" />
            <span>{t("knowledge")}</span>
          </>
        }
        title={t("knowledge")}
        actions={
          <SegmentedControl<TabValue>
            ariaLabel={t("knowledge")}
            value={tab}
            onChange={setTab}
            options={[
              { value: "documents", label: t("documents") },
              { value: "faqs", label: t("faqs") },
              { value: "test", label: t("testBot") },
            ]}
          />
        }
      />
      {tab === "documents" ? <DocumentsTab businessId={businessId} /> : null}
      {tab === "faqs" ? <FaqsTab businessId={businessId} /> : null}
      {tab === "test" ? <TestBotTab businessId={businessId} /> : null}
    </section>
  );
}

function DocumentsTab({ businessId }: { businessId: number | null }) {
  const { t, i18n } = useTranslation();
  const queryClient = useQueryClient();
  const inputRef = useRef<HTMLInputElement>(null);
  const [uploadError, setUploadError] = useState("");
  const [deleteTarget, setDeleteTarget] = useState<Doc | null>(null);

  const docsQuery = useQuery({
    queryKey: ["documents", businessId],
    queryFn: () => apiFetch<Paginated<Doc>>("/api/v1/dashboard/documents/", { businessId }),
    enabled: Boolean(businessId),
    refetchInterval: (query) => {
      const rows = query.state.data?.results ?? [];
      return rows.some((doc) => ["pending", "processing"].includes(doc.status)) ? 2000 : false;
    },
  });

  const uploadMutation = useMutation({
    mutationFn: (file: File) => {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("title", file.name);
      return apiFetch<Doc>("/api/v1/dashboard/documents/", {
        method: "POST",
        formData,
        businessId,
      });
    },
    onSuccess: () => {
      setUploadError("");
      toast.success(t("uploaded"));
      void queryClient.invalidateQueries({ queryKey: ["documents", businessId] });
    },
    onError: () => setUploadError(t("errorTitle")),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) =>
      apiFetch(`/api/v1/dashboard/documents/${id}/`, { method: "DELETE", businessId }),
    onSuccess: () => {
      setDeleteTarget(null);
      toast.success(t("delete"));
      void queryClient.invalidateQueries({ queryKey: ["documents", businessId] });
    },
  });

  const handleFile = (file: File | undefined) => {
    if (!file) return;
    const ext = file.name.includes(".") ? file.name.split(".").pop()?.toLowerCase() ?? "" : "";
    if (!ALLOWED_EXTENSIONS.includes(ext)) {
      setUploadError(t("invalidFile"));
      return;
    }
    if (file.size > MAX_BYTES) {
      setUploadError(t("fileTooLarge"));
      return;
    }
    setUploadError("");
    uploadMutation.mutate(file);
  };

  const documents = useMemo(() => docsQuery.data?.results ?? [], [docsQuery.data]);

  return (
    <div className="space-y-5">
      <Card className="p-4">
        <div
          onDragOver={(event) => event.preventDefault()}
          onDrop={(event) => {
            event.preventDefault();
            handleFile(event.dataTransfer.files?.[0]);
          }}
          className="flex flex-col items-center justify-center gap-2 rounded-control border border-dashed border-line-strong bg-canvas px-6 py-8 text-center transition-colors duration-fast hover:border-primary"
        >
          <span className="flex h-11 w-11 items-center justify-center rounded-control border border-line bg-surface text-ink">
            <Upload aria-hidden="true" className="h-[18px] w-[18px]" strokeWidth={1.75} />
          </span>
          <p className="mt-1 font-display text-lg font-semibold text-ink">{t("uploadTitle")}</p>
          <p className="text-sm text-ink-muted">{t("uploadHint")}</p>
          <input
            ref={inputRef}
            id="document-upload"
            type="file"
            accept=".pdf,.docx,.txt,.md,.csv"
            aria-label={t("uploadTitle")}
            className="sr-only"
            onChange={(event) => {
              handleFile(event.target.files?.[0]);
              event.target.value = "";
            }}
          />
          <Button variant="outline" size="sm" className="mt-2" onClick={() => inputRef.current?.click()} loading={uploadMutation.isPending}>
            {uploadMutation.isPending ? t("uploading") : t("uploadTitle")}
          </Button>
          {uploadError ? (
            <p role="alert" className="mt-1 text-sm text-danger">
              {uploadError}
            </p>
          ) : null}
        </div>
      </Card>

      {docsQuery.isLoading ? (
        <div className="space-y-2">
          <Skeleton className="h-16 w-full" />
          <Skeleton className="h-16 w-full" />
        </div>
      ) : docsQuery.isError ? (
        <Card role="alert" className="text-center">
          <p className="text-sm text-danger">{t("loadFailed")}</p>
          <Button className="mt-3" variant="outline" onClick={() => void docsQuery.refetch()}>
            {t("retry")}
          </Button>
        </Card>
      ) : documents.length === 0 ? (
        <EmptyState
          icon={<FileText aria-hidden="true" className="h-7 w-7" strokeWidth={1.75} />}
          title={t("documents")}
          description={t("uploadHint")}
        />
      ) : (
        <ul className="overflow-hidden rounded-card border border-line bg-surface">
          {documents.map((doc) => {
            const stepIndex = progressStepIndex(doc.status, doc.progress_stage);
            return (
              <li key={doc.id} className="border-b border-line last:border-b-0">
                <div className="flex flex-wrap items-start justify-between gap-3 px-5 py-4 transition-colors duration-fast hover:bg-canvas">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="truncate font-display text-base font-semibold text-ink">{doc.title}</p>
                      <Badge variant="outline">{doc.file_type}</Badge>
                      <Badge variant={doc.status === "ready" ? "success" : doc.status === "failed" ? "danger" : "primary"}>
                        {doc.status === "failed" ? t("failed") : t(doc.status === "ready" ? "ready" : "reading")}
                      </Badge>
                    </div>
                    <p className="mt-1 font-mono text-[10px] text-ink-muted">
                      {new Intl.DateTimeFormat(i18n.language === "bn" ? "bn-BD" : "en-US", {
                        dateStyle: "medium",
                      }).format(new Date(doc.created_at))}
                    </p>
                    {doc.status === "failed" ? (
                      <p role="alert" className="mt-2 text-sm text-danger">
                        {doc.error_message || t("failed")}
                      </p>
                    ) : (
                      <ol className="mt-3 flex flex-wrap items-center gap-x-2 gap-y-1" aria-label={t("uploaded")}>
                        {STEP_KEYS.map((key, index) => (
                          <li
                            key={key}
                            aria-current={index === stepIndex ? "step" : undefined}
                            className={`flex items-center gap-1.5 text-xs ${
                              index <= stepIndex ? "font-medium text-ink" : "text-ink-muted"
                            }`}
                          >
                            <span
                              aria-hidden="true"
                              className={`h-1.5 w-1.5 rounded-full ${
                                index <= stepIndex ? "bg-primary" : "bg-line-strong"
                              }`}
                            />
                            {t(key)}
                            {index < STEP_KEYS.length - 1 ? (
                              <span className="ml-1 text-ink-muted" aria-hidden="true">
                                /
                              </span>
                            ) : null}
                          </li>
                        ))}
                      </ol>
                    )}
                  </div>
                  <Button
                    variant="ghost"
                    size="icon"
                    aria-label={`${t("delete")} ${doc.title}`}
                    onClick={() => setDeleteTarget(doc)}
                  >
                    <Trash2 aria-hidden="true" className="h-[18px] w-[18px]" strokeWidth={1.75} />
                  </Button>
                </div>
              </li>
            );
          })}
        </ul>
      )}

      <Modal
        open={deleteTarget !== null}
        onClose={() => setDeleteTarget(null)}
        title={t("deleteConfirmTitle")}
        footer={
          <>
            <Button variant="outline" onClick={() => setDeleteTarget(null)}>
              {t("cancel")}
            </Button>
            <Button
              variant="danger"
              loading={deleteMutation.isPending}
              onClick={() => deleteTarget && deleteMutation.mutate(deleteTarget.id)}
            >
              {t("delete")}
            </Button>
          </>
        }
      >
        <p className="text-md text-ink-muted">{deleteTarget?.title}</p>
      </Modal>
    </div>
  );
}

function FaqsTab({ businessId }: { businessId: number | null }) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [editor, setEditor] = useState<Partial<Faq> | null>(null);
  const [editorLang, setEditorLang] = useState<"en" | "bn">("en");
  const [editorError, setEditorError] = useState("");
  const [deleteTarget, setDeleteTarget] = useState<Faq | null>(null);

  const faqsQuery = useQuery({
    queryKey: ["faqs", businessId],
    queryFn: () => apiFetch<Paginated<Faq>>("/api/v1/dashboard/faqs/", { businessId }),
    enabled: Boolean(businessId),
  });

  const saveMutation = useMutation({
    mutationFn: (value: Partial<Faq>) => {
      const body = {
        question_en: value.question_en ?? "",
        question_bn: value.question_bn ?? "",
        answer_en: value.answer_en ?? "",
        answer_bn: value.answer_bn ?? "",
      };
      if (value.id) {
        return apiFetch(`/api/v1/dashboard/faqs/${value.id}/`, {
          method: "PATCH",
          body,
          businessId,
        });
      }
      return apiFetch("/api/v1/dashboard/faqs/", { method: "POST", body, businessId });
    },
    onSuccess: () => {
      toast.success(t("faqSaved"));
      setEditor(null);
      void queryClient.invalidateQueries({ queryKey: ["faqs", businessId] });
    },
    onError: () => setEditorError(t("errorTitle")),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) =>
      apiFetch(`/api/v1/dashboard/faqs/${id}/`, { method: "DELETE", businessId }),
    onSuccess: () => {
      setDeleteTarget(null);
      toast.success(t("delete"));
      void queryClient.invalidateQueries({ queryKey: ["faqs", businessId] });
    },
  });

  const faqs = useMemo(() => faqsQuery.data?.results ?? [], [faqsQuery.data]);

  const submitEditor = () => {
    if (!editor) return;
    const hasQuestion = (editor.question_en ?? "").trim() || (editor.question_bn ?? "").trim();
    const hasAnswer = (editor.answer_en ?? "").trim() || (editor.answer_bn ?? "").trim();
    if (!hasQuestion || !hasAnswer) {
      setEditorError(`${t("questionEn")} · ${t("answerEn")}`);
      return;
    }
    setEditorError("");
    saveMutation.mutate(editor);
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <span className="font-mono text-[11px] text-ink-muted">
          {faqs.length} {t("faqs")}
        </span>
        <Button
          onClick={() => {
            setEditor({});
            setEditorLang("en");
            setEditorError("");
          }}
        >
          {t("newFaq")}
        </Button>
      </div>
      {faqsQuery.isLoading ? (
        <Skeleton className="h-24 w-full" />
      ) : faqsQuery.isError ? (
        <Card role="alert" className="text-center">
          <p className="text-sm text-danger">{t("loadFailed")}</p>
          <Button className="mt-3" variant="outline" onClick={() => void faqsQuery.refetch()}>
            {t("retry")}
          </Button>
        </Card>
      ) : faqs.length === 0 ? (
        <EmptyState title={t("faqs")} description={t("faqsEmptyBody")} />
      ) : (
        <ul className="overflow-hidden rounded-card border border-line bg-surface">
          {faqs.map((faq) => (
            <li key={faq.id} className="border-b border-line last:border-b-0">
              <div className="flex items-start justify-between gap-3 px-5 py-4 transition-colors duration-fast hover:bg-canvas">
                <div className="min-w-0">
                  <p className="font-display text-base font-semibold text-ink">{faq.question_en || faq.question_bn}</p>
                  <p className="mt-1 line-clamp-2 text-sm text-ink-muted">{faq.answer_en || faq.answer_bn}</p>
                </div>
                <div className="flex shrink-0 gap-1">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => {
                      setEditor(faq);
                      setEditorLang("en");
                      setEditorError("");
                    }}
                  >
                    {t("edit")}
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    aria-label={`${t("delete")} ${faq.question_en || faq.question_bn}`}
                    onClick={() => setDeleteTarget(faq)}
                  >
                    <Trash2 aria-hidden="true" className="h-[18px] w-[18px]" strokeWidth={1.75} />
                  </Button>
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}

      <Modal
        open={editor !== null}
        onClose={() => setEditor(null)}
        title={editor?.id ? t("edit") : t("newFaq")}
        footer={
          <>
            <Button variant="outline" onClick={() => setEditor(null)}>
              {t("cancel")}
            </Button>
            <Button loading={saveMutation.isPending} onClick={submitEditor}>
              {t("faqSaved")}
            </Button>
          </>
        }
      >
        <div className="space-y-3">
          <div role="tablist" aria-label={t("faqs")} className="flex gap-5 border-b border-line">
            <button
              type="button"
              role="tab"
              aria-selected={editorLang === "en"}
              onClick={() => setEditorLang("en")}
              className={`-mb-px min-h-10 border-b-2 px-0.5 text-sm font-medium transition-colors duration-fast ${
                editorLang === "en" ? "border-primary text-ink" : "border-transparent text-ink-muted hover:text-ink"
              }`}
            >
              {t("faqEditorEnglish")}
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={editorLang === "bn"}
              onClick={() => setEditorLang("bn")}
              className={`-mb-px min-h-10 border-b-2 px-0.5 text-sm font-medium transition-colors duration-fast ${
                editorLang === "bn" ? "border-primary text-ink" : "border-transparent text-ink-muted hover:text-ink"
              }`}
            >
              {t("faqEditorBangla")}
            </button>
          </div>
          {editorLang === "en" ? (
            <>
              <div>
                <Label htmlFor="faq-question-en">{t("questionEn")}</Label>
                <Input
                  id="faq-question-en"
                  value={editor?.question_en ?? ""}
                  onChange={(event) => setEditor({ ...editor, question_en: event.target.value })}
                />
              </div>
              <div>
                <Label htmlFor="faq-answer-en">{t("answerEn")}</Label>
                <Textarea
                  id="faq-answer-en"
                  value={editor?.answer_en ?? ""}
                  onChange={(event) => setEditor({ ...editor, answer_en: event.target.value })}
                />
              </div>
            </>
          ) : (
            <>
              <div>
                <Label htmlFor="faq-question-bn">{t("questionBn")}</Label>
                <Input
                  id="faq-question-bn"
                  lang="bn"
                  value={editor?.question_bn ?? ""}
                  onChange={(event) => setEditor({ ...editor, question_bn: event.target.value })}
                />
              </div>
              <div>
                <Label htmlFor="faq-answer-bn">{t("answerBn")}</Label>
                <Textarea
                  id="faq-answer-bn"
                  lang="bn"
                  value={editor?.answer_bn ?? ""}
                  onChange={(event) => setEditor({ ...editor, answer_bn: event.target.value })}
                />
              </div>
            </>
          )}
          {editorError ? (
            <p role="alert" className="text-sm text-danger">
              {editorError}
            </p>
          ) : null}
        </div>
      </Modal>

      <Modal
        open={deleteTarget !== null}
        onClose={() => setDeleteTarget(null)}
        title={t("deleteConfirmTitle")}
        footer={
          <>
            <Button variant="outline" onClick={() => setDeleteTarget(null)}>
              {t("cancel")}
            </Button>
            <Button
              variant="danger"
              loading={deleteMutation.isPending}
              onClick={() => deleteTarget && deleteMutation.mutate(deleteTarget.id)}
            >
              {t("delete")}
            </Button>
          </>
        }
      >
        <p className="text-md text-ink-muted">{deleteTarget?.question_en || deleteTarget?.question_bn}</p>
      </Modal>
    </div>
  );
}

function TestBotTab({ businessId }: { businessId: number | null }) {
  const { t } = useTranslation();
  const [messages, setMessages] = useState<TestMessage[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  const send = async (text: string) => {
    const message = text.trim();
    if (!message || pending) return;
    setError("");
    setMessages((previous) => [...previous, { role: "customer", content: message }]);
    setInput("");
    setPending(true);
    try {
      const data = await apiFetch<{
        conversation_id: string;
        reply: string;
        sources: Source[];
        needs_human: boolean;
      }>("/api/v1/dashboard/test-chat/", {
        method: "POST",
        body: { message, conversation_id: conversationId },
        businessId,
      });
      setConversationId(data.conversation_id);
      setMessages((previous) => [
        ...previous,
        {
          role: "bot",
          content: data.reply,
          sources: data.sources,
          needs_human: data.needs_human,
        },
      ]);
    } catch {
      setError(t("errorTitle"));
    } finally {
      setPending(false);
    }
  };

  return (
    <div className="flex min-h-[28rem] flex-col overflow-hidden rounded-card border border-line bg-surface">
      <div className="flex flex-1 flex-col gap-3 overflow-y-auto bg-canvas p-4" role="log" aria-live="polite">
        {messages.length === 0 ? (
          <div className="flex flex-1 flex-col items-center justify-center gap-4 py-8 text-center">
            <span className="flex h-11 w-11 items-center justify-center rounded-control border border-line bg-surface text-primary">
              <Send aria-hidden="true" className="h-[18px] w-[18px]" strokeWidth={1.75} />
            </span>
            <div>
              <p className="font-display text-lg font-semibold text-ink">{t("testBot")}</p>
              <p className="mt-1 text-sm text-ink-muted">{t("suggestionTitle")}</p>
            </div>
            <div className="flex max-w-lg flex-wrap justify-center gap-2">
              {["What is the return policy?", "আপনাদের রিটার্ন পলিসি কী?", "Where is my order?"].map(
                (question) => (
                  <button
                    key={question}
                    type="button"
                    lang={/[\u0980-\u09FF]/.test(question) ? "bn" : "en"}
                    onClick={() => void send(question)}
                    className="min-h-10 rounded-control border border-line bg-surface px-3.5 py-2 text-sm text-ink transition-colors duration-fast hover:border-line-strong hover:bg-sunken"
                  >
                    {question}
                  </button>
                ),
              )}
            </div>
          </div>
        ) : (
          messages.map((message, index) =>
            message.role === "customer" ? (
              <div key={index} className="flex justify-end">
                <div className="max-w-[82%] rounded-[14px] rounded-br-[4px] bg-ink px-4 py-2.5 text-sm leading-relaxed text-canvas">
                  {message.content}
                </div>
              </div>
            ) : (
              <div key={index} className="flex items-start gap-2.5">
                <span
                  aria-hidden="true"
                  className="mt-3 flex h-7 w-7 shrink-0 items-center justify-center rounded-control bg-primary-soft font-mono text-[10px] font-semibold text-primary"
                >
                  AI
                </span>
                <div className="max-w-[82%] rounded-[14px] rounded-tl-[4px] border border-line bg-surface px-4 py-3 text-sm leading-relaxed text-ink">
                  <p>{message.content}</p>
                  {message.needs_human ? (
                    <Badge variant="warning" className="mt-2">
                      {t("needsHuman")}
                    </Badge>
                  ) : null}
                  {message.sources && message.sources.length > 0 ? (
                    <div className="mt-2.5 space-y-1.5 border-t border-line pt-2.5">
                      {message.sources.map((source) => (
                        <details key={source.chunk_id} className="rounded-control border border-line bg-canvas p-2.5 text-xs">
                          <summary className="cursor-pointer font-medium text-primary">
                            {t("source")}: {source.document_title}
                            {source.page ? ` · ${source.page}` : ""}
                          </summary>
                          <p className="mt-1.5 leading-relaxed text-ink">{source.passage}</p>
                        </details>
                      ))}
                    </div>
                  ) : null}
                </div>
              </div>
            ),
          )
        )}
        {pending ? <p className="px-2 font-mono text-[11px] text-ink-muted">{t("botThinking")}</p> : null}
      </div>
      {error ? (
        <p role="alert" className="border-t border-line px-4 py-2 text-sm text-danger">
          {error}
        </p>
      ) : null}
      <form
        className="border-t border-line bg-surface p-3"
        onSubmit={(event) => {
          event.preventDefault();
          void send(input);
        }}
      >
        <Label htmlFor="test-bot-input" className="sr-only">
          {t("testBotPlaceholder")}
        </Label>
        <div className="flex flex-wrap gap-2">
          <Input
            id="test-bot-input"
            value={input}
            placeholder={t("testBotPlaceholder")}
            className="min-w-[12rem] flex-1 bg-canvas"
            onChange={(event) => setInput(event.target.value)}
          />
          <Button type="submit" loading={pending} disabled={!input.trim()}>
            <Send aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
            {t("send")}
          </Button>
          <Button
            variant="ghost"
            onClick={() => {
              setMessages([]);
              setConversationId(null);
            }}
          >
            {t("clearChat")}
          </Button>
        </div>
      </form>
    </div>
  );
}
