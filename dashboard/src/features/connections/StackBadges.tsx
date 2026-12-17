import { useTranslation } from "react-i18next";
import { Badge } from "@asc/design";
import type { StackReport } from "@/api/connections";

export default function StackBadges({ report }: { report: StackReport }) {
  const { t } = useTranslation();
  const items = [
    ["language", report.language],
    ["framework", report.framework],
    ["orm", report.orm],
    ["db", report.db_engine || ""],
  ].filter(([, value]) => value && value !== "unknown");
  if (items.length === 0) return null;
  const evidence = report.evidence?.length ? report.evidence.join(", ") : "";
  return (
    <section aria-labelledby="stack-title" className="space-y-2">
      <h3 id="stack-title" className="text-sm font-semibold text-ink">
        {t("stackTitle")}
      </h3>
      <div className="flex flex-wrap items-center gap-2">
        {items.map(([key, value]) => (
          <Badge key={key} variant="primary">
            {String(value)}
          </Badge>
        ))}
        {evidence ? (
          <span className="text-xs text-ink-muted" title={evidence}>
            {t("stackEvidence")}: {evidence}
          </span>
        ) : null}
      </div>
    </section>
  );
}
