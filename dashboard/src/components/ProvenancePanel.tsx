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
  return (
    <section
      aria-labelledby="provenance-title"
      className="rounded-card border border-line bg-surface p-4"
    >
      <div className="mb-3 flex items-center justify-between gap-2">
        <h3 id="provenance-title" className="text-sm font-semibold text-ink">
          {t("answerProvenance")}
        </h3>
        <span className="nums text-xs font-medium text-ink-muted">
          {confidenceLabel(message.confidence)} · {Math.round(confidence * 100)}%
        </span>
      </div>
      <Progress value={confidence * 100} label={t("answerProvenance")} />
      <div className="mt-4 space-y-3">
        {message.sources.length === 0 ? (
          <p className="text-sm text-ink-muted">{t("provenanceEmpty")}</p>
        ) : (
          message.sources.map((source) => (
            <article
              key={`${source.chunk_id}-${source.document_title}`}
              className="rounded-control border border-line bg-canvas p-3"
            >
              <div className="flex items-start gap-2">
                <FileText
                  aria-hidden="true"
                  className="mt-0.5 h-4 w-4 shrink-0 text-primary"
                  strokeWidth={1.75}
                />
                <div>
                  <p className="text-sm font-semibold text-ink">{source.document_title}</p>
                  {source.page !== null && source.page !== undefined ? (
                    <p className="nums text-xs text-ink-muted">
                      Page {source.page}
                    </p>
                  ) : null}
                </div>
              </div>
              <blockquote className="mt-2 border-l-2 border-primary pl-3 text-sm text-ink">
                {source.passage}
              </blockquote>
            </article>
          ))
        )}
      </div>
      <Button variant="secondary" size="sm" className="mt-4 w-full" onClick={onFix}>
        <Wrench aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
        {t("wrongAnswer")}
      </Button>
    </section>
  );
}
