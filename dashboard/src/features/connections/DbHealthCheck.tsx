import { useTranslation } from "react-i18next";
import { ShieldCheck } from "lucide-react";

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
      <p
        role="status"
        className="flex items-center gap-2 rounded-control border-l-2 border-success bg-success-soft px-3.5 py-2.5 text-sm font-medium text-success"
      >
        <ShieldCheck aria-hidden="true" className="h-4 w-4 shrink-0" strokeWidth={1.75} />
        {t("dbReadOnlyOk")}
      </p>
    );
  }
  return (
    <div role="status" className="rounded-control border-l-2 border-accent bg-accent-soft px-3.5 py-2.5 text-ink">
      <p className="text-sm font-semibold text-ink">{t("dbWriteWarningTitle")}</p>
      <p className="mt-0.5 text-sm text-ink-muted">{warning || t("dbWriteWarningHint")}</p>
    </div>
  );
}
