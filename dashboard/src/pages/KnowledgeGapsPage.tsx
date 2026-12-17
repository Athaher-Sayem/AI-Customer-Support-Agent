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
    <section className="mx-auto max-w-4xl space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-ink">{t("knowledgeGapsTitle")}</h1>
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
      </div>

      {gapsQuery.isLoading ? (
        <div className="space-y-2">
          <Skeleton className="h-24 w-full" />
          <Skeleton className="h-24 w-full" />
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
          icon={<Lightbulb aria-hidden="true" className="h-8 w-8" strokeWidth={1.75} />}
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
        <ul className="space-y-3">
          {gaps.map((gap) => (
            <li key={gap.id}>
              <Card className="p-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant="primary" className="nums">
                        ×{gap.count}
                      </Badge>
                      <Badge variant="outline">{gap.language}</Badge>
                    </div>
                    <p className="mt-2 text-md font-medium text-ink" lang={gap.language === "bn" ? "bn" : "en"}>
                      {gap.question}
                    </p>
                    {gap.variants.length > 0 ? (
                      <details className="mt-2 text-sm text-ink-muted">
                        <summary className="cursor-pointer">
                          {gap.variants.length} {t("variantsLabel")}
                        </summary>
                        <ul className="mt-1 list-disc space-y-1 pl-5">
                          {gap.variants.map((variant, index) => (
                            <li key={`${gap.id}-variant-${index}`}>{variant}</li>
                          ))}
                        </ul>
                      </details>
                    ) : null}
                    <p className="mt-2 text-xs text-ink-muted">
                      {t("lastAsked")}: {formatRelative(gap.last_seen, i18n.language)}
                    </p>
                  </div>
                  <Button size="sm" onClick={() => openDrawer(gap)}>
                    {t("answerIt")}
                  </Button>
                </div>
              </Card>
            </li>
          ))}
        </ul>
      )}

      <Drawer
        open={selected !== null}
        onClose={() => setSelected(null)}
        title={t("answerIt")}
        footer={
          <div className="space-y-2">
            {validation ? (
              <p role="alert" className="text-sm text-danger">
                {validation}
              </p>
            ) : null}
            <Button
              className="w-full"
              loading={promoteMutation.isPending}
              onClick={publish}
            >
              {t("publishToKb")}
            </Button>
          </div>
        }
      >
        {selected ? (
          <div className="space-y-4">
            <div>
              <p className="text-sm font-medium text-ink-muted">{t("answerIt")}</p>
              <p
                className="mt-1 rounded-control border border-line bg-canvas p-3 text-md text-ink"
                lang={selected.language === "bn" ? "bn" : "en"}
              >
                {selected.question}
              </p>
            </div>
            <div>
              <Label htmlFor="gap-answer-en">{t("answerEn")}</Label>
              <Textarea
                id="gap-answer-en"
                value={answerEn}
                onChange={(event) => setAnswerEn(event.target.value)}
              />
            </div>
            <div>
              <Label htmlFor="gap-answer-bn">{t("answerBn")}</Label>
              <Textarea
                id="gap-answer-bn"
                lang="bn"
                value={answerBn}
                onChange={(event) => setAnswerBn(event.target.value)}
              />
            </div>
            <div>
              <h3 className="mb-2 text-sm font-semibold text-ink">{t("previewLabel")}</h3>
              <div className="space-y-3 rounded-card border border-line bg-canvas p-3">
                <div>
                  <p className="mb-1 text-xs font-medium text-ink-muted">{t("faqEditorBangla")}</p>
                  <div
                    lang="bn"
                    data-testid="preview-bn"
                    className="max-w-[90%] rounded-card border border-line bg-surface px-3 py-2 text-ink"
                  >
                    {preview.bn || "—"}
                  </div>
                </div>
                <div>
                  <p className="mb-1 text-xs font-medium text-ink-muted">{t("faqEditorEnglish")}</p>
                  <div
                    lang="en"
                    data-testid="preview-en"
                    className="max-w-[90%] rounded-card border border-line bg-surface px-3 py-2 text-ink"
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
