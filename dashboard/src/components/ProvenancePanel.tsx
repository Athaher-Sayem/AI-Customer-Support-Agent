import { useTranslation } from "react-i18next";
import { FileText, Wrench } from "lucide-react";
import { Button, Progress } from "@asc/design";

export type ProvenanceSource = {
  chunk_id: number;
  document_title: string;
  page: number | null;
  passage: string;
  score: number;
};

export type SelectedBotMessage = {
  id: number;
  content: string;
  sources: ProvenanceSource[];
  confidence: number | null;
};

function confidenceLabel(confidence: number | null): string {
  if (confidence === null || confidence === undefined) return "—";
  if (confidence >= 0.8) return "High";
  if (confidence >= 0.6) return "Medium";
  return "Low";
}

export default function ProvenancePanel({
  message,
  onFix,
}: {
  message: SelectedBotMessage;
  onFix: () => void;
}) {
  const { t } = useTranslation();
  const confidence = message.confidence ?? 0;
  const tier = confidenceLabel(message.confidence);
  return (
    <section
      aria-labelledby="provenance-title"
      className="overflow-hidden rounded-card border border-line bg-surface"
    >
      <div className="flex items-center justify-between gap-2 border-b border-line bg-canvas px-4 py-3">
        <h3 id="provenance-title" className="font-display text-base font-semibold tracking-tight text-ink">
          {t("answerProvenance")}
        </h3>
        <span className="nums inline-flex items-center gap-1.5 font-mono text-[11px] text-ink-muted">
          <span className="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden="true" />
          {tier} · {Math.round(confidence * 100)}%
        </span>
      </div>
      <div className="space-y-4 p-4">
        <Progress value={confidence * 100} label={t("answerProvenance")} />
        <div className="space-y-3">
          {message.sources.length === 0 ? (
            <p className="rounded-control border border-dashed border-line px-3 py-4 text-sm text-ink-muted">
              {t("provenanceEmpty")}
            </p>
          ) : (
            message.sources.map((source, index) => (
              <article
                key={`${source.chunk_id}-${source.document_title}`}
                className="rounded-control border border-line bg-canvas p-3.5"
              >
                <div className="flex items-center justify-between gap-2 font-mono text-[10px] text-ink-muted">
                  <span>SOURCE {String(index + 1).padStart(2, "0")}</span>
                  {source.page !== null && source.page !== undefined ? (
                    <span className="rounded-xs border border-line-strong bg-surface px-1.5 py-0.5 font-mono text-[10px] text-ink-muted">
                      Page {source.page}
                    </span>
                  ) : null}
                </div>
                <div className="mt-2 flex items-start gap-2">
                  <FileText
                    aria-hidden="true"
                    className="mt-0.5 h-4 w-4 shrink-0 text-primary"
                    strokeWidth={1.75}
                  />
                  <p className="font-display text-sm font-semibold leading-snug text-ink">
                    {source.document_title}
                  </p>
                </div>
                <blockquote className="mt-2.5 border-l-2 border-accent bg-surface px-3 py-2 text-sm leading-relaxed text-ink">
                  {source.passage}
                </blockquote>
              </article>
            ))
          )}
        </div>
        <Button variant="outline" size="sm" className="w-full" onClick={onFix}>
          <Wrench aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
          {t("wrongAnswer")}
        </Button>
      </div>
    </section>
  );
}
