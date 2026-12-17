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
    <section className="mx-auto max-w-5xl space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-ink">{t("knowledge")}</h1>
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
      </div>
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
    <div className="space-y-4">
      <Card>
        <div
          onDragOver={(event) => event.preventDefault()}
          onDrop={(event) => {
            event.preventDefault();
            handleFile(event.dataTransfer.files?.[0]);
          }}
          className="flex flex-col items-center justify-center gap-2 rounded-card border border-dashed border-ink-muted bg-canvas px-6 py-8 text-center"
        >
          <Upload aria-hidden="true" className="h-6 w-6 text-primary" strokeWidth={1.75} />
          <p className="text-md font-medium text-ink">{t("uploadTitle")}</p>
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
          <Button variant="secondary" size="sm" onClick={() => inputRef.current?.click()} loading={uploadMutation.isPending}>
            {uploadMutation.isPending ? t("uploading") : t("uploadTitle")}
          </Button>
          {uploadError ? (
            <p role="alert" className="text-sm text-danger">
              {uploadError}
            </p>
          ) : null}
        </div>
      </Card>

      {docsQuery.isLoading ? (
        <div className="space-y-2">
          <Skeleton className="h-20 w-full" />
          <Skeleton className="h-20 w-full" />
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
          icon={<FileText aria-hidden="true" className="h-8 w-8" strokeWidth={1.75} />}
          title={t("documents")}
          description={t("uploadHint")}
        />
      ) : (
        <ul className="space-y-3">
          {documents.map((doc) => {
            const stepIndex = progressStepIndex(doc.status, doc.progress_stage);
            return (
              <li key={doc.id}>
                <Card className="p-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="truncate text-md font-medium text-ink">{doc.title}</p>
                        <Badge variant="outline">{doc.file_type}</Badge>
                        <Badge variant={doc.status === "ready" ? "success" : doc.status === "failed" ? "danger" : "primary"}>
                          {doc.status === "failed" ? t("failed") : t(doc.status === "ready" ? "ready" : "reading")}
                        </Badge>
                      </div>
                      <p className="mt-1 text-xs text-ink-muted">
                        {new Intl.DateTimeFormat(i18n.language === "bn" ? "bn-BD" : "en-US", {
                          dateStyle: "medium",
                        }).format(new Date(doc.created_at))}
                      </p>
                      {doc.status === "failed" ? (
                        <p role="alert" className="mt-2 text-sm text-danger">
                          {doc.error_message || t("failed")}
                        </p>
                      ) : (
                        <ol className="mt-3 flex flex-wrap gap-2" aria-label={t("uploaded")}>
                          {STEP_KEYS.map((key, index) => (
                            <li
                              key={key}
                              aria-current={index === stepIndex ? "step" : undefined}
                              className={`rounded-full border px-2.5 py-0.5 text-xs font-medium ${
                                index <= stepIndex
                                  ? "border-primary bg-primary-soft text-primary"
                                  : "border-line bg-surface text-ink-muted"
                              }`}
                            >
                              {t(key)}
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
                      <Trash2 aria-hidden="true" className="h-5 w-5" strokeWidth={1.75} />
                    </Button>
                  </div>
                </Card>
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
      <div className="flex justify-end">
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
        <EmptyState title={t("faqs")} description={t("newFaq")} />
      ) : (
        <ul className="space-y-2">
          {faqs.map((faq) => (
            <li key={faq.id}>
              <Card className="flex items-start justify-between gap-3 p-4">
                <div className="min-w-0">
                  <p className="text-md font-medium text-ink">{faq.question_en || faq.question_bn}</p>
                  <p className="mt-1 line-clamp-2 text-sm text-ink-muted">{faq.answer_en || faq.answer_bn}</p>
                </div>
                <div className="flex shrink-0 gap-1">
                  <Button
                    variant="ghost"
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
                    <Trash2 aria-hidden="true" className="h-5 w-5" strokeWidth={1.75} />
                  </Button>
                </div>
              </Card>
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
          <div role="tablist" aria-label={t("faqs")} className="flex gap-2">
            <Button
              role="tab"
              aria-selected={editorLang === "en"}
              variant={editorLang === "en" ? "primary" : "outline"}
              size="sm"
              onClick={() => setEditorLang("en")}
            >
              {t("faqEditorEnglish")}
            </Button>
            <Button
              role="tab"
              aria-selected={editorLang === "bn"}
              variant={editorLang === "bn" ? "primary" : "outline"}
              size="sm"
              onClick={() => setEditorLang("bn")}
            >
              {t("faqEditorBangla")}
            </Button>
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
    <Card className="flex min-h-[28rem] flex-col p-4">
      <div className="flex-1 space-y-3 overflow-y-auto" role="log" aria-live="polite">
        {messages.length === 0 ? (
          <div className="space-y-3 py-4 text-center">
            <p className="text-md font-medium text-ink">{t("testBot")}</p>
            <div className="flex flex-wrap justify-center gap-2">
              {["What is the return policy?", "আপনাদের রিটার্ন পলিসি কী?", "Where is my order?"].map(
                (question) => (
                  <Button key={question} variant="outline" size="sm" onClick={() => void send(question)}>
                    {question}
                  </Button>
                ),
              )}
            </div>
          </div>
        ) : (
          messages.map((message, index) =>
            message.role === "customer" ? (
              <div key={index} className="flex justify-end">
                <div className="max-w-[82%] rounded-card bg-primary px-4 py-2 text-primary-ink">
                  {message.content}
                </div>
              </div>
            ) : (
              <div key={index} className="flex justify-start">
                <div className="max-w-[82%] rounded-card border border-line bg-surface px-4 py-2 text-ink">
                  <p>{message.content}</p>
                  {message.needs_human ? (
                    <Badge variant="warning" className="mt-2">
                      {t("needsHuman")}
                    </Badge>
                  ) : null}
                  {message.sources && message.sources.length > 0 ? (
                    <div className="mt-2 space-y-1">
                      {message.sources.map((source) => (
                        <details key={source.chunk_id} className="rounded-control border border-line bg-canvas p-2 text-xs">
                          <summary className="cursor-pointer font-medium text-primary">
                            {t("source")}: {source.document_title}
                            {source.page ? ` · ${source.page}` : ""}
                          </summary>
                          <p className="mt-1 text-ink">{source.passage}</p>
                        </details>
                      ))}
                    </div>
                  ) : null}
                </div>
              </div>
            ),
          )
        )}
        {pending ? <p className="text-sm text-ink-muted">{t("botThinking")}</p> : null}
      </div>
      {error ? (
        <p role="alert" className="mt-2 text-sm text-danger">
          {error}
        </p>
      ) : null}
      <form
        className="mt-3 border-t border-line pt-3"
        onSubmit={(event) => {
          event.preventDefault();
          void send(input);
        }}
      >
        <Label htmlFor="test-bot-input" className="sr-only">
          {t("testBotPlaceholder")}
        </Label>
        <div className="flex gap-2">
          <Input
            id="test-bot-input"
            value={input}
            placeholder={t("testBotPlaceholder")}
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
    </Card>
  );
}
