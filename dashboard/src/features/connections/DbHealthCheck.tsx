import { useTranslation } from "react-i18next";
import { AlertTriangle, ShieldCheck } from "lucide-react";

export default function DbHealthCheck({
  hasWriteAccess,
  warning,
}: {
  hasWriteAccess: boolean | null;
  warning: string;
}) {
  const { t } = useTranslation();
  if (hasWriteAccess === null || hasWriteAccess === undefined) return null;
  if (!hasWriteAccess) {
    return (
      <p className="flex items-center gap-2 rounded-card border border-primary bg-primary-soft px-4 py-3 text-sm font-medium text-success">
        <ShieldCheck aria-hidden="true" className="h-4 w-4 shrink-0" strokeWidth={1.75} />
        {t("dbReadOnlyOk")}
      </p>
    );
  }
  return (
    <div
      role="status"
      className="flex items-start gap-3 rounded-card border border-accent bg-surface px-4 py-3 text-ink"
    >
      <AlertTriangle aria-hidden="true" className="mt-0.5 h-5 w-5 shrink-0 text-danger" strokeWidth={1.75} />
      <div>
        <p className="text-sm font-semibold text-ink">{t("dbWriteWarningTitle")}</p>
        <p className="text-sm text-ink-muted">{warning || t("dbWriteWarningHint")}</p>
      </div>
    </div>
  );
}
