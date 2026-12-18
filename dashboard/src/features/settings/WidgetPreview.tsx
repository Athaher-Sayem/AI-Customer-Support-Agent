import { useTranslation } from "react-i18next";
import { pickReadableText } from "@asc/design";
import type { WidgetSettings } from "@/api/settings";

export const HEX_COLOR_RE = /^#[0-9A-Fa-f]{6}$/;

export default function WidgetPreview({
  settings,
  language,
}: {
  settings: WidgetSettings;
  language: "en" | "bn";
}) {
  const { t } = useTranslation();
  const validColor = HEX_COLOR_RE.test(settings.brand_color);
  const brand = validColor ? settings.brand_color : "var(--primary)";
  const ink = validColor ? pickReadableText(settings.brand_color) : "var(--primary-ink)";
  const greeting =
    language === "bn" ? settings.widget_greeting_bn : settings.widget_greeting_en;
  const replies = (settings.quick_replies[language] ?? []).filter((item) => item.trim());
  const initial = "S";
  const shapeClass =
    settings.launcher_shape === "circle"
      ? "rounded-full"
      : settings.launcher_shape === "rounded"
        ? "rounded-[14px]"
        : "rounded-[8px]";

  return (
    <div
      data-testid="widget-preview"
      className="rounded-card border border-line bg-surface p-3 shadow-elev2 sm:p-4"
    >
      <div className="relative overflow-hidden rounded-card border border-line bg-canvas">
        <div className="flex items-center gap-2.5 border-b border-line bg-surface px-3.5 py-3">
          <span
            data-testid="preview-brand"
            className="flex h-9 w-9 shrink-0 items-center justify-center overflow-hidden rounded-control text-sm font-bold"
            style={{ backgroundColor: brand, color: ink }}
          >
            {settings.logo_url ? (
              <img src={settings.logo_url} alt="" className="h-full w-full object-cover" />
            ) : (
              initial
            )}
          </span>
          <div className="min-w-0 flex-1">
            <p className="truncate font-display text-sm font-semibold leading-tight text-ink">
              {t("business")}
            </p>
            <p className="mt-0.5 flex items-center gap-1.5 text-[11px] text-ink-muted">
              <span className="h-1.5 w-1.5 rounded-full bg-success" aria-hidden="true" />
              {t("previewOnline")}
            </p>
          </div>
          <span className="font-mono text-[10px] font-medium text-ink-muted" lang={language}>
            {language === "bn" ? "বাংলা" : "EN"}
          </span>
        </div>

        <div className="min-h-[252px] space-y-2.5 px-3.5 py-4">
          <div className="flex items-start gap-2">
            <span
              aria-hidden="true"
              className="flex h-6 w-6 shrink-0 items-center justify-center rounded-control bg-primary-soft font-mono text-[10px] font-semibold text-primary"
            >
              AI
            </span>
            <p
              data-testid="preview-greeting"
              className="max-w-[82%] rounded-[12px] rounded-tl-[3px] border border-line bg-surface px-3 py-2 text-sm leading-relaxed text-ink"
              lang={language}
            >
              {greeting || t("previewCustomer")}
            </p>
          </div>

          <div className="flex justify-end pt-1">
            <p
              className="max-w-[82%] rounded-[12px] rounded-br-[3px] px-3 py-2 text-sm leading-relaxed"
              style={{ backgroundColor: brand, color: ink }}
              lang={language}
            >
              {t("previewCustomer")}
            </p>
          </div>

          <div className="flex justify-start">
            <p
              className="max-w-[85%] rounded-[12px] rounded-tl-[3px] border border-line bg-surface px-3 py-2 text-sm leading-relaxed text-ink"
              lang={language}
            >
              {t("previewReply")}
            </p>
          </div>

          <div data-testid="preview-quick-replies" className="flex flex-wrap gap-1.5 pt-1.5">
            {replies.map((reply) => (
              <span
                key={reply}
                className="rounded-control border border-line-strong bg-surface px-2.5 py-1 text-xs text-ink"
                lang={language}
              >
                {reply}
              </span>
            ))}
          </div>
        </div>

        {settings.powered_by ? (
          <p
            data-testid="preview-powered-by"
            className="border-t border-line bg-surface px-3 py-1.5 text-center font-mono text-[9px] text-ink-muted"
          >
            {t("previewPoweredBy")}
          </p>
        ) : null}

        <span
          data-testid="preview-launcher"
          aria-hidden="true"
          data-position={settings.launcher_position}
          data-shape={settings.launcher_shape}
          className={`absolute bottom-5 flex h-11 w-11 items-center justify-center shadow-elev2 ${
            settings.launcher_position === "left" ? "left-5" : "right-5"
          } ${shapeClass}`}
          style={{ backgroundColor: brand, color: ink }}
        >
          <svg
            aria-hidden="true"
            width="18"
            height="18"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.75"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M21 12a8.5 8.5 0 0 1-8.5 8.5H5l-2 2V12A8.5 8.5 0 0 1 11.5 3.5h1A8.5 8.5 0 0 1 21 12Z" />
          </svg>
        </span>
      </div>
    </div>
  );
}
