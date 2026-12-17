import { useState } from "react";
import { useTranslation } from "react-i18next";
import WidgetSettingsPage from "./WidgetSettingsPage";
import BusinessSettings from "./BusinessSettings";
import WidgetKeysPanel from "./WidgetKeysPanel";

type Tab = "widget" | "business" | "keys";

export default function SettingsPage() {
  const { t } = useTranslation();
  const [tab, setTab] = useState<Tab>("widget");
  const tabs: Array<{ id: Tab; labelKey: string }> = [
    { id: "widget", labelKey: "settingsWidgetTab" },
    { id: "business", labelKey: "settingsBusinessTab" },
    { id: "keys", labelKey: "settingsKeysTab" },
  ];
  return (
    <section className="mx-auto max-w-6xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-ink">{t("settingsTitle")}</h1>
        <p className="mt-1 text-sm text-ink-muted">{t("settingsSubtitle")}</p>
      </div>
      <div role="tablist" aria-label={t("settingsTitle")} className="flex flex-wrap gap-2 border-b border-line pb-2">
        {tabs.map((item) => (
          <button
            key={item.id}
            type="button"
            role="tab"
            aria-selected={tab === item.id}
            aria-controls={`settings-panel-${item.id}`}
            id={`settings-tab-${item.id}`}
            onClick={() => setTab(item.id)}
            className={`min-h-11 rounded-control px-4 text-sm font-semibold transition-colors ${
              tab === item.id
                ? "bg-primary-soft text-primary"
                : "text-ink-muted hover:bg-primary-soft hover:text-ink"
            }`}
          >
            {t(item.labelKey)}
          </button>
        ))}
      </div>
      <div
        role="tabpanel"
        id={`settings-panel-${tab}`}
        aria-labelledby={`settings-tab-${tab}`}
      >
        {tab === "widget" ? <WidgetSettingsPage /> : null}
        {tab === "business" ? <BusinessSettings /> : null}
        {tab === "keys" ? <WidgetKeysPanel /> : null}
      </div>
    </section>
  );
}
