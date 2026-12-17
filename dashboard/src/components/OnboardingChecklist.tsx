import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { CheckCircle2, Circle, X } from "lucide-react";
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
    <Card className="border-primary" aria-labelledby="onboarding-title">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h2 id="onboarding-title" className="text-xl font-semibold text-ink">
              {t("onboardingTitle")}
            </h2>
            <Badge variant="primary">
              <span className="nums">
                {done}/{checklist.length}
              </span>
            </Badge>
          </div>
          <p className="mt-1 text-sm text-ink-muted">
            {t("onboardingAddKnowledge")} · {t("onboardingConnectStore")} · {t("onboardingTestBot")} ·{" "}
            {t("onboardingAddWidget")}
          </p>
        </div>
        {canDismiss ? (
          <Button variant="ghost" size="sm" onClick={onDismiss} aria-label={t("dismiss")}>
            <X aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
            {t("dismiss")}
          </Button>
        ) : null}
      </div>
      <div className="mt-4">
        <Progress value={percent} label={t("onboardingTitle")} />
      </div>
      <ol className="mt-4 grid gap-3 sm:grid-cols-2">
        {checklist.map((item, index) => {
          const meta = ITEM_LABELS[item.key] ?? { labelKey: item.key, path: "/" };
          return (
            <li
              key={item.key}
              className="flex min-h-11 items-center justify-between gap-3 rounded-control border border-line bg-canvas px-3 py-2"
            >
              <span className="flex items-center gap-2 text-base text-ink">
                {item.done ? (
                  <CheckCircle2 aria-hidden="true" className="h-5 w-5 text-success" strokeWidth={1.75} />
                ) : (
                  <Circle aria-hidden="true" className="h-5 w-5 text-ink-muted" strokeWidth={1.75} />
                )}
                <span>
                  <span className="sr-only">
                    {index + 1}. {item.done ? t("ready") : ""}{" "}
                  </span>
                  {t(meta.labelKey)}
                </span>
              </span>
              {!item.done ? (
                <Link
                  to={meta.path}
                  className="text-sm font-medium text-primary underline-offset-2 hover:underline"
                >
                  {t("viewAll")}
                </Link>
              ) : (
                <Badge variant="primary">{t("ready")}</Badge>
              )}
            </li>
          );
        })}
      </ol>
    </Card>
  );
}
