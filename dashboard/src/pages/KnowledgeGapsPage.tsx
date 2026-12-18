import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { Lightbulb, MessageSquarePlus } from "lucide-react";
import {
  Badge,
  Button,
  Card,
  Drawer,
  EmptyState,
  Label,
  PageHeader,
  SegmentedControl,
  Skeleton,
  Textarea,
} from "@asc/design";
import { apiFetch, type Paginated } from "@/lib/api";
import { useBusinessId } from "@/lib/business";
import { formatRelative } from "@/lib/format";

type Gap = {
  id: number;
  question: string;
  language: string;
  count: number;
  variants: string[];
  first_seen: string;
  last_seen: string;
  status: string;
  resolved_faq_id: number | null;
};

type GapStatus = "open" | "answered" | "ignored";

export default function KnowledgeGapsPage() {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const businessId = useBusinessId();
  const [statusFilter, setStatusFilter] = useState<GapStatus>("open");
  const [selected, setSelected] = useState<Gap | null>(null);
  const [answerBn, setAnswerBn] = useState("");
  const [answerEn, setAnswerEn] = useState("");
  const [preview, setPreview] = useState({ bn: "", en: "" });
  const [validation, setValidation] = useState("");

  const gapsQuery = useQuery({
    queryKey: ["knowledge-gaps", businessId, statusFilter],
    queryFn: () =>
      apiFetch<Paginated<Gap>>(
        `/api/v1/dashboard/knowledge-gaps/?status=${statusFilter}`,
        { businessId },
      ),
    enabled: Boolean(businessId),
  });

  const gaps = useMemo(() => gapsQuery.data?.results ?? [], [gapsQuery.data]);

  useEffect(() => {
    if (!selected) return;
    const bn = answerBn.trim();
    const en = answerEn.trim();
    setPreview({ bn: bn || en, en: en || bn });
    if (!bn && !en) return undefined;
    const timer = window.setTimeout(() => {
      apiFetch<{ bn: string; en: string }>(
        `/api/v1/dashboard/knowledge-gaps/${selected.id}/preview/`,
        { method: "POST", body: { answer_en: en, answer_bn: bn }, businessId },
      )
        .then((data) => setPreview(data))
        .catch(() => {
          // keep local fallback preview
        });
    }, 250);
    return () => window.clearTimeout(timer);
  }, [selected, answerBn, answerEn, businessId]);

  const promoteMutation = useMutation({
    mutationFn: () =>
      apiFetch(`/api/v1/dashboard/knowledge-gaps/${selected?.id}/promote/`, {
        method: "POST",
        body: { answer_en: answerEn.trim(), answer_bn: answerBn.trim() },
        businessId,
      }),
    onSuccess: () => {
      toast.success(t("published"));
      setSelected(null);
      void queryClient.invalidateQueries({ queryKey: ["knowledge-gaps", businessId] });
      void queryClient.invalidateQueries({ queryKey: ["overview", businessId] });
    },
    onError: () => toast.error(t("errorTitle")),
  });

  const openDrawer = (gap: Gap) => {
    setSelected(gap);
    setAnswerBn("");
    setAnswerEn("");
    setPreview({ bn: "", en: "" });
    setValidation("");
  };

  const publish = () => {
    if (!answerBn.trim() && !answerEn.trim()) {
      setValidation(t("answerEn"));
      return;
    }
    setValidation("");
    promoteMutation.mutate();
  };

  return (
    <section className="mx-auto max-w-5xl space-y-6">
      <PageHeader
        meta={
          <>
            <span className="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden="true" />
            <span className="nums">{gaps.length}</span>
            <span>· {t("knowledgeGapsTitle")}</span>
          </>
        }
        title={t("knowledgeGapsTitle")}
        actions={
          <SegmentedControl<GapStatus>
            ariaLabel={t("knowledgeGapsTitle")}
            value={statusFilter}
            onChange={setStatusFilter}
            options={[
              { value: "open", label: t("open") },
              { value: "answered", label: t("answered") },
              { value: "ignored", label: t("ignored") },
            ]}
          />
        }
      />

      {gapsQuery.isLoading ? (
        <div className="overflow-hidden rounded-card border border-line bg-surface">
          {[0, 1, 2].map((row) => (
            <div key={row} className="border-b border-line p-5 last:border-b-0">
              <Skeleton className="h-16 w-full" />
            </div>
          ))}
        </div>
      ) : gapsQuery.isError ? (
        <Card role="alert" className="text-center">
          <p className="text-sm text-danger">{t("loadFailed")}</p>
          <Button className="mt-3" variant="outline" onClick={() => void gapsQuery.refetch()}>
            {t("retry")}
          </Button>
        </Card>
      ) : gaps.length === 0 ? (
        <EmptyState
          icon={<Lightbulb aria-hidden="true" className="h-7 w-7" strokeWidth={1.75} />}
          title={t("noOpenGaps")}
          description={t("noOpenGapsBody")}
          action={
            <Button onClick={() => navigate("/knowledge?tab=test")}>
              <MessageSquarePlus aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
              {t("askTestQuestion")}
            </Button>
          }
        />
      ) : (
        <ul className="overflow-hidden rounded-card border border-line bg-surface">
          {gaps.map((gap, index) => (
            <li key={gap.id} className="border-b border-line last:border-b-0">
              <div className="grid grid-cols-[auto_minmax(0,1fr)_auto] items-start gap-4 px-5 py-5 transition-colors duration-fast hover:bg-canvas sm:gap-6 sm:px-6">
                <div className="flex w-16 flex-col items-center gap-1 border-r border-line pr-4 sm:w-20 sm:pr-6">
                  <span className="nums font-display text-3xl font-bold leading-none tracking-tight text-ink">
                    ×{gap.count}
                  </span>
                  <span className="font-mono text-[10px] text-ink-muted">
                    #{String(index + 1).padStart(2, "0")}
                  </span>
                </div>
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="outline">{gap.language}</Badge>
                    <span className="text-xs text-ink-muted">
                      {t("lastAsked")}: {formatRelative(gap.last_seen, i18n.language)}
                    </span>
                  </div>
                  <p
                    className="mt-2 font-display text-lg font-semibold leading-snug tracking-tight text-ink"
                    lang={gap.language === "bn" ? "bn" : "en"}
                  >
                    {gap.question}
                  </p>
                  {gap.variants.length > 0 ? (
                    <details className="group mt-2 text-sm text-ink-muted">
                      <summary className="cursor-pointer select-none text-[13px] font-medium text-ink-muted transition-colors hover:text-ink">
                        {gap.variants.length} {t("variantsLabel")}
                      </summary>
                      <ul className="mt-2 space-y-1.5 border-l-2 border-line pl-3">
                        {gap.variants.map((variant, variantIndex) => (
                          <li key={`${gap.id}-variant-${variantIndex}`} className="text-[13px] text-ink-muted">
                            {variant}
                          </li>
                        ))}
                      </ul>
                    </details>
                  ) : null}
                </div>
                <Button size="sm" onClick={() => openDrawer(gap)}>
                  {t("answerIt")}
                </Button>
              </div>
            </li>
          ))}
        </ul>
      )}

      <Drawer
        open={selected !== null}
        onClose={() => setSelected(null)}
        title={t("answerIt")}
        widthClass="max-w-[560px]"
        footer={
          <div className="space-y-2">
            {validation ? (
              <p role="alert" className="text-sm text-danger">
                {validation}
              </p>
            ) : null}
            <Button className="w-full" loading={promoteMutation.isPending} onClick={publish}>
              {t("publishToKb")}
            </Button>
          </div>
        }
      >
        {selected ? (
          <div className="space-y-5">
            <div>
              <p className="mb-1.5 font-mono text-[10px] font-medium text-ink-muted">QUESTION</p>
              <p
                className="rounded-control border border-line bg-canvas p-3.5 font-display text-base font-medium leading-snug text-ink"
                lang={selected.language === "bn" ? "bn" : "en"}
              >
                {selected.question}
              </p>
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <Label htmlFor="gap-answer-en">{t("answerEn")}</Label>
                <Textarea
                  id="gap-answer-en"
                  value={answerEn}
                  className="min-h-32 bg-surface text-sm"
                  onChange={(event) => setAnswerEn(event.target.value)}
                />
              </div>
              <div>
                <Label htmlFor="gap-answer-bn">{t("answerBn")}</Label>
                <Textarea
                  id="gap-answer-bn"
                  lang="bn"
                  value={answerBn}
                  className="min-h-32 bg-surface text-sm"
                  onChange={(event) => setAnswerBn(event.target.value)}
                />
              </div>
            </div>
            <div>
              <h3 className="mb-2 font-display text-base font-semibold text-ink">{t("previewLabel")}</h3>
              <div className="grid gap-3 rounded-card border border-line bg-canvas p-3 sm:grid-cols-2">
                <div>
                  <p className="mb-1.5 font-mono text-[10px] text-ink-muted">{t("faqEditorBangla")}</p>
                  <div
                    lang="bn"
                    data-testid="preview-bn"
                    className="rounded-[14px] rounded-tl-[4px] border border-line bg-surface px-3 py-2.5 text-sm text-ink"
                  >
                    {preview.bn || "—"}
                  </div>
                </div>
                <div>
                  <p className="mb-1.5 font-mono text-[10px] text-ink-muted">{t("faqEditorEnglish")}</p>
                  <div
                    lang="en"
                    data-testid="preview-en"
                    className="rounded-[14px] rounded-tl-[4px] border border-line bg-surface px-3 py-2.5 text-sm text-ink"
                  >
                    {preview.en || "—"}
                  </div>
                </div>
              </div>
            </div>
          </div>
        ) : null}
      </Drawer>
    </section>
  );
}
