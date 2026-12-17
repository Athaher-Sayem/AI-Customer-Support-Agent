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
  return (
    <div
      data-testid="widget-preview"
      className="relative mx-auto w-full max-w-[380px] rounded-widget border border-line bg-canvas p-4 shadow-elev2"
    >
      <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-muted">
        {t("previewTitle")} · {language === "bn" ? "বাংলা" : "EN"}
      </p>
      <div className="overflow-hidden rounded-widget border border-line bg-surface">
        <div className="flex items-center gap-2 border-b border-line px-3 py-2.5">
          <span
            data-testid="preview-brand"
            className="flex h-9 w-9 items-center justify-center overflow-hidden rounded-full text-sm font-bold"
            style={{ backgroundColor: brand, color: ink }}
          >
            {settings.logo_url ? (
              <img src={settings.logo_url} alt="" className="h-full w-full object-cover" />
            ) : (
              initial
            )}
          </span>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold text-ink">{t("business")}</p>
            <p className="text-xs text-ink-muted">{t("previewOnline")}</p>
          </div>
        </div>
        <div className="space-y-2 bg-canvas px-3 py-3">
          <p data-testid="preview-greeting" className="text-sm text-ink" lang={language}>
            {greeting || t("previewCustomer")}
          </p>
          <div className="flex justify-end">
            <p
              className="max-w-[80%] rounded-overlay px-3 py-2 text-sm"
              style={{ backgroundColor: brand, color: ink }}
              lang={language}
            >
              {t("previewCustomer")}
            </p>
          </div>
          <div className="flex justify-start">
            <p className="max-w-[85%] rounded-overlay border border-line bg-surface px-3 py-2 text-sm text-ink" lang={language}>
              {t("previewReply")}
            </p>
          </div>
          <div data-testid="preview-quick-replies" className="flex flex-wrap gap-1.5 pt-1">
            {replies.map((reply) => (
              <span
                key={reply}
                className="rounded-full border border-line bg-surface px-2.5 py-1 text-xs text-ink"
                lang={language}
              >
                {reply}
              </span>
            ))}
          </div>
        </div>
        {settings.powered_by ? (
          <p data-testid="preview-powered-by" className="border-t border-line px-3 py-1.5 text-center text-[11px] text-ink-muted">
            {t("previewPoweredBy")}
          </p>
        ) : null}
      </div>
      <span
        data-testid="preview-launcher"
        aria-hidden="true"
        data-position={settings.launcher_position}
        data-shape={settings.launcher_shape}
        className={`absolute bottom-5 flex h-11 w-11 items-center justify-center text-sm font-bold shadow-elev2 ${
          settings.launcher_position === "left" ? "left-5" : "right-5"
        } ${settings.launcher_shape === "circle" ? "rounded-full" : settings.launcher_shape === "rounded" ? "rounded-2xl" : "rounded-lg"}`}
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
  );
}
