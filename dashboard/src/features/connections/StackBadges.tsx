import { useTranslation } from "react-i18next";
import type { StackReport } from "@/api/connections";

export default function StackBadges({ report }: { report: StackReport }) {
  const { t } = useTranslation();
  const items = [
    ["Language", report.language],
    ["Framework", report.framework],
    ["ORM", report.orm],
    ["Database", report.db_engine || ""],
  ].filter(([, value]) => value && value !== "unknown");
  if (items.length === 0) return null;
  const evidence = report.evidence?.length ? report.evidence.join(", ") : "";
  return (
    <section aria-labelledby="stack-title" className="space-y-2">
      <h3 id="stack-title" className="font-mono text-[10px] font-medium tracking-[0.06em] text-ink-muted">
        {t("stackTitle")}
      </h3>
      <dl className="flex flex-wrap items-center gap-x-5 gap-y-2">
        {items.map(([label, value]) => (
          <div key={label} className="flex items-baseline gap-1.5">
            <dt className="font-mono text-[10px] text-ink-muted">{label}</dt>
            <dd className="font-mono text-xs font-medium text-ink">{String(value)}</dd>
          </div>
        ))}
      </dl>
      {evidence ? (
        <p className="text-xs text-ink-muted" title={evidence}>
          {t("stackEvidence")}: {evidence}
        </p>
      ) : null}
    </section>
  );
}
