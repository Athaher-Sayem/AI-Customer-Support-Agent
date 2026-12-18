import { useState } from "react";
import { useTranslation } from "react-i18next";
import { PageHeader } from "@asc/design";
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
      <PageHeader
        meta={
          <>
            <span className="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden="true" />
            <span>{t("settingsTitle")}</span>
          </>
        }
        title={t("settingsTitle")}
        description={t("settingsSubtitle")}
      />
      <div
        role="tablist"
        aria-label={t("settingsTitle")}
        className="flex flex-wrap gap-6 border-b border-line"
      >
        {tabs.map((item) => {
          const active = tab === item.id;
          return (
            <button
              key={item.id}
              type="button"
              role="tab"
              aria-selected={active}
              aria-controls={`settings-panel-${item.id}`}
              id={`settings-tab-${item.id}`}
              onClick={() => setTab(item.id)}
              className={`-mb-px min-h-10 border-b-2 px-0.5 text-sm font-medium transition-colors duration-fast ${
                active
                  ? "border-primary text-ink"
                  : "border-transparent text-ink-muted hover:text-ink"
              }`}
            >
              {t(item.labelKey)}
            </button>
          );
        })}
      </div>
      <div role="tabpanel" id={`settings-panel-${tab}`} aria-labelledby={`settings-tab-${tab}`}>
        {tab === "widget" ? <WidgetSettingsPage /> : null}
        {tab === "business" ? <BusinessSettings /> : null}
        {tab === "keys" ? <WidgetKeysPanel /> : null}
      </div>
    </section>
  );
}
