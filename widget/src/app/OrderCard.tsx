import type { WidgetLanguage } from "../config";
import { t } from "../i18n";

export type OrderCardStep = {
  key?: string;
  label_en?: string;
  label_bn?: string;
  done?: boolean;
};

export type OrderCardBlock = {
  type: "order_card";
  order_ref?: string;
  status?: string;
  status_label_en?: string;
  status_label_bn?: string;
  steps?: OrderCardStep[];
  courier?: string | null;
  tracking_number?: string | null;
  estimated_delivery?: string | null;
  terminal?: boolean;
};

function formatDate(value: string | null | undefined, language: WidgetLanguage): string | null {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(language === "bn" ? "bn-BD" : "en-US", {
    dateStyle: "medium",
  }).format(date);
}

export default function OrderCard({
  block,
  language,
}: {
  block: OrderCardBlock;
  language: WidgetLanguage;
}) {
  const statusLabel =
    (language === "bn" ? block.status_label_bn : block.status_label_en) ||
    block.status_label_en ||
    block.status_label_bn ||
    block.status ||
    "";
  const steps = block.steps ?? [];
  const eta = formatDate(block.estimated_delivery, language);
  return (
    <div className="asc-card" data-testid="order-card">
      <div className="asc-card-row">
        <h4 className="asc-card-title">{t("orderStatus", language)}</h4>
        <span className="asc-chip-badge" data-warn={block.terminal ? "true" : "false"}>
          {statusLabel}
        </span>
      </div>
      <div className="asc-card-row">
        <span>{t("orderRef", language)}</span>
        <strong className="asc-nums">{block.order_ref}</strong>
      </div>
      {block.terminal ? null : (
        <ol className="asc-steps" aria-label={t("orderStatus", language)}>
          {steps.map((step, index) => {
            const label =
              (language === "bn" ? step.label_bn : step.label_en) ||
              step.label_en ||
              step.label_bn ||
              step.key ||
              String(index + 1);
            return (
              <li
                key={step.key ?? index}
                className="asc-step"
                data-done={step.done ? "true" : "false"}
              >
                <span className="asc-step-icon" aria-hidden="true">
                  {step.done ? "✓" : index + 1}
                </span>
                <span>{label}</span>
              </li>
            );
          })}
        </ol>
      )}
      {block.courier ? (
        <div className="asc-card-row">
          <span>{t("courier", language)}</span>
          <strong>{block.courier}</strong>
        </div>
      ) : null}
      {block.tracking_number ? (
        <div className="asc-card-row">
          <span>{t("tracking", language)}</span>
          <strong className="asc-nums">{block.tracking_number}</strong>
        </div>
      ) : null}
      {eta ? (
        <div className="asc-card-row">
          <span>{t("eta", language)}</span>
          <strong>{eta}</strong>
        </div>
      ) : null}
    </div>
  );
}
