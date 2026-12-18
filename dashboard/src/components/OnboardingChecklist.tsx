import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { Check, CheckCircle2, Circle, X } from "lucide-react";
import { Badge, Button, Card, Progress } from "@asc/design";

export type ChecklistItem = { key: string; done: boolean };

const ITEM_LABELS: Record<string, { labelKey: string; path: string }> = {
  add_knowledge: { labelKey: "onboardingAddKnowledge", path: "/knowledge" },
  connect_store: { labelKey: "onboardingConnectStore", path: "/connections" },
  test_bot: { labelKey: "onboardingTestBot", path: "/knowledge?tab=test" },
  add_widget: { labelKey: "onboardingAddWidget", path: "/settings" },
};

export function OnboardingChecklist({
  checklist,
  onDismiss,
  canDismiss = true,
}: {
  checklist: ChecklistItem[];
  onDismiss: () => void;
  canDismiss?: boolean;
}) {
  const { t } = useTranslation();
  const done = checklist.filter((item) => item.done).length;
  const percent = checklist.length ? (done / checklist.length) * 100 : 0;
  return (
    <Card className="overflow-hidden p-0" aria-labelledby="onboarding-title">
      <div className="flex flex-wrap items-start justify-between gap-4 px-6 pb-4 pt-5">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="font-mono text-[11px] text-ink-muted">SETUP</span>
            <h2 id="onboarding-title" className="font-display text-xl font-semibold tracking-tight text-ink">
              {t("onboardingTitle")}
            </h2>
            <Badge variant="primary">
              <span className="nums">
                {done}/{checklist.length}
              </span>
            </Badge>
          </div>
          <p className="mt-1.5 text-sm text-ink-muted">
            {t("onboardingAddKnowledge")} · {t("onboardingConnectStore")} · {t("onboardingTestBot")} ·{" "}
            {t("onboardingAddWidget")}
          </p>
        </div>
        {canDismiss ? (
          <Button variant="ghost" size="sm" onClick={onDismiss} aria-label={t("dismiss")} className="-mr-2">
            <X aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
            {t("dismiss")}
          </Button>
        ) : null}
      </div>
      <div className="px-6 pb-5">
        <Progress value={percent} label={t("onboardingTitle")} />
      </div>
      <ol className="grid border-t border-line sm:grid-cols-2">
        {checklist.map((item, index) => {
          const meta = ITEM_LABELS[item.key] ?? { labelKey: item.key, path: "/" };
          return (
            <li
              key={item.key}
              className="flex min-h-14 items-center justify-between gap-3 border-b border-line px-6 py-3 sm:odd:border-r"
            >
              <span className="flex min-w-0 items-center gap-3 text-sm text-ink">
                <span className="nums w-5 shrink-0 font-mono text-[11px] text-ink-muted">
                  {String(index + 1).padStart(2, "0")}
                </span>
                {item.done ? (
                  <CheckCircle2 aria-hidden="true" className="h-4 w-4 shrink-0 text-success" strokeWidth={1.75} />
                ) : (
                  <Circle aria-hidden="true" className="h-4 w-4 shrink-0 text-ink-muted" strokeWidth={1.75} />
                )}
                <span className="truncate">
                  <span className="sr-only">
                    {index + 1}. {item.done ? t("ready") : ""}{" "}
                  </span>
                  {t(meta.labelKey)}
                </span>
              </span>
              {!item.done ? (
                <Link
                  to={meta.path}
                  className="shrink-0 text-xs font-semibold text-primary underline decoration-primary underline-offset-4 hover:text-ink"
                >
                  {t("viewAll")}
                </Link>
              ) : (
                <Badge variant="success">
                  <Check aria-hidden="true" className="h-3 w-3" strokeWidth={2} />
                  {t("ready")}
                </Badge>
              )}
            </li>
          );
        })}
      </ol>
    </Card>
  );
}
