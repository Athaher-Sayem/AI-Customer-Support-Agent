import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { Check } from "lucide-react";
import { Button, Input, Label, Notice, Select, Skeleton } from "@asc/design";
import {
  getBusinessSettings,
  patchBusinessSettings,
  type BusinessSettings,
} from "@/api/settings";

const DAY_KEYS = ["dayMon", "dayTue", "dayWed", "dayThu", "dayFri", "daySat", "daySun"];
const TIME_RE = /^([01]\d|2[0-3]):[0-5]\d$/;

type FormState = {
  name: string;
  name_bn: string;
  escalation_email: string;
  days: number[];
  open: string;
  close: string;
  supported: string[];
  defaultLanguage: "en" | "bn";
  timezone: string;
};

function fromServer(data: BusinessSettings): FormState {
  const hours = (data.business_hours ?? {}) as { days?: number[]; open?: string; close?: string };
  return {
    name: data.name ?? "",
    name_bn: data.name_bn ?? "",
    escalation_email: data.escalation_email ?? "",
    days: Array.isArray(hours.days) ? hours.days : [],
    open: hours.open ?? "09:00",
    close: hours.close ?? "18:00",
    supported: data.supported_languages?.length ? data.supported_languages : ["en", "bn"],
    defaultLanguage: data.default_language === "bn" ? "bn" : "en",
    timezone: data.timezone || "Asia/Dhaka",
  };
}

function CheckTile({
  checked,
  onChange,
  children,
}: {
  checked: boolean;
  onChange: (checked: boolean) => void;
  children: React.ReactNode;
}) {
  return (
    <label
      className={`inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-control border px-3.5 text-sm font-medium transition-colors duration-fast has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-primary has-[:focus-visible]:ring-offset-2 ${
        checked
          ? "border-ink bg-ink text-canvas"
          : "border-line-strong bg-surface text-ink hover:border-ink-muted hover:bg-sunken"
      }`}
    >
      <input
        type="checkbox"
        checked={checked}
        onChange={(event) => onChange(event.target.checked)}
        className="sr-only"
      />
      <span
        aria-hidden="true"
        className={`flex h-3.5 w-3.5 items-center justify-center rounded-xs border font-mono text-[9px] leading-none ${
          checked ? "border-accent bg-accent text-ink" : "border-line-strong bg-transparent"
        }`}
      >
        {checked ? <Check aria-hidden="true" className="h-2.5 w-2.5" strokeWidth={3} /> : null}
      </span>
      {children}
    </label>
  );
}

export default function BusinessSettings() {
  const { t } = useTranslation();
  const [form, setForm] = useState<FormState | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      setForm(fromServer(await getBusinessSettings()));
    } catch (err) {
      setError(err instanceof Error ? err.message : t("loadFailed"));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (loading || !form) {
    if (error) {
      return (
        <Notice tone="danger" role="alert">
          <p className="font-medium text-ink">{error}</p>
          <Button className="mt-3" variant="outline" size="sm" onClick={() => void load()}>
            {t("retry")}
          </Button>
        </Notice>
      );
    }
    return (
      <div className="space-y-5 rounded-card border border-line bg-surface p-6" aria-busy="true">
        <Skeleton className="h-5 w-32" />
        <Skeleton className="h-11 w-full" />
        <div className="grid gap-4 sm:grid-cols-2">
          <Skeleton className="h-11 w-full" />
          <Skeleton className="h-11 w-full" />
        </div>
        <Skeleton className="h-28 w-full" />
      </div>
    );
  }

  const update = (patch: Partial<FormState>) => {
    setSaved(false);
    setError(null);
    setForm((previous) => (previous ? { ...previous, ...patch } : previous));
  };

  const toggleDay = (day: number, checked: boolean) => {
    const next = checked
      ? Array.from(new Set([...form.days, day])).sort((a, b) => a - b)
      : form.days.filter((item) => item !== day);
    update({ days: next });
  };

  const toggleLanguage = (lang: string, checked: boolean) => {
    const next = checked
      ? Array.from(new Set([...form.supported, lang]))
      : form.supported.filter((item) => item !== lang);
    update({ supported: next });
  };

  const save = async () => {
    if (form.days.length > 0 && (!TIME_RE.test(form.open) || !TIME_RE.test(form.close))) {
      setError(t("hoursInvalid"));
      return;
    }
    if (form.supported.length === 0 || !form.supported.includes(form.defaultLanguage)) {
      setError(t("languagesInvalid"));
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const updated = await patchBusinessSettings({
        name: form.name,
        name_bn: form.name_bn,
        escalation_email: form.escalation_email,
        business_hours:
          form.days.length === 0
            ? {}
            : { days: form.days, open: form.open, close: form.close },
        supported_languages: form.supported,
        default_language: form.defaultLanguage,
      });
      setForm(fromServer(updated));
      setSaved(true);
      toast.success(t("businessSaved"));
    } catch (err) {
      setError(err instanceof Error ? err.message : t("loadFailed"));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="overflow-hidden rounded-card border border-line bg-surface">
        <section className="space-y-4 p-5 sm:p-6">
          <div className="flex items-center gap-2 border-b border-line pb-3">
            <span className="h-1.5 w-1.5 shrink-0 rounded-xs bg-accent" aria-hidden="true" />
            <span className="font-mono text-[10px] font-medium tracking-[0.08em] text-ink-muted">01</span>
            <span className="h-px flex-1 bg-line" aria-hidden="true" />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <Label htmlFor="business-name">{t("businessName")}</Label>
              <Input
                id="business-name"
                value={form.name}
                onChange={(event) => update({ name: event.target.value })}
              />
            </div>
            <div>
              <Label htmlFor="business-name-bn">{t("businessNameBn")}</Label>
              <Input
                id="business-name-bn"
                lang="bn"
                value={form.name_bn}
                onChange={(event) => update({ name_bn: event.target.value })}
              />
            </div>
            <div className="sm:col-span-2">
              <Label htmlFor="business-email">{t("escalationEmail")}</Label>
              <Input
                id="business-email"
                type="email"
                value={form.escalation_email}
                onChange={(event) => update({ escalation_email: event.target.value })}
              />
            </div>
          </div>
        </section>

        <section className="space-y-4 border-t border-line p-5 sm:p-6">
          <div className="flex items-center gap-2 border-b border-line pb-3">
            <span className="h-1.5 w-1.5 shrink-0 rounded-xs bg-accent" aria-hidden="true" />
            <span className="font-mono text-[10px] font-medium tracking-[0.08em] text-ink-muted">02</span>
            <span className="h-px flex-1 bg-line" aria-hidden="true" />
          </div>
          <fieldset className="space-y-3">
            <div>
              <legend className="font-display text-base font-semibold text-ink">{t("hoursTitle")}</legend>
              <p className="mt-0.5 text-xs text-ink-muted">{t("hoursHint")}</p>
            </div>
            <div className="flex flex-wrap gap-2">
              {DAY_KEYS.map((key, day) => (
                <CheckTile
                  key={key}
                  checked={form.days.includes(day)}
                  onChange={(checked) => toggleDay(day, checked)}
                >
                  {t(key)}
                </CheckTile>
              ))}
            </div>
            <div className="grid max-w-md gap-4 sm:grid-cols-2">
              <div>
                <Label htmlFor="hours-open">{t("openTime")}</Label>
                <Input
                  id="hours-open"
                  type="time"
                  className="font-mono text-sm"
                  value={form.open}
                  onChange={(event) => update({ open: event.target.value })}
                />
              </div>
              <div>
                <Label htmlFor="hours-close">{t("closeTime")}</Label>
                <Input
                  id="hours-close"
                  type="time"
                  className="font-mono text-sm"
                  value={form.close}
                  onChange={(event) => update({ close: event.target.value })}
                />
              </div>
            </div>
          </fieldset>
        </section>

        <section className="space-y-4 border-t border-line p-5 sm:p-6">
          <div className="flex items-center gap-2 border-b border-line pb-3">
            <span className="h-1.5 w-1.5 shrink-0 rounded-xs bg-accent" aria-hidden="true" />
            <span className="font-mono text-[10px] font-medium tracking-[0.08em] text-ink-muted">03</span>
            <span className="h-px flex-1 bg-line" aria-hidden="true" />
          </div>
          <fieldset className="space-y-4">
            <legend className="font-display text-base font-semibold text-ink">{t("languagesTitle")}</legend>
            <div className="flex flex-wrap gap-2">
              {["en", "bn"].map((lang) => (
                <CheckTile
                  key={lang}
                  checked={form.supported.includes(lang)}
                  onChange={(checked) => toggleLanguage(lang, checked)}
                >
                  <span lang={lang}>{lang === "bn" ? t("langBn") : t("langEn")}</span>
                </CheckTile>
              ))}
            </div>
            <div className="max-w-xs">
              <Label htmlFor="default-language">{t("defaultLanguage")}</Label>
              <Select
                id="default-language"
                value={form.defaultLanguage}
                onChange={(event) =>
                  update({ defaultLanguage: event.target.value as "en" | "bn" })
                }
              >
                <option value="en">{t("langEn")}</option>
                <option value="bn">{t("langBn")}</option>
              </Select>
            </div>
          </fieldset>
        </section>
      </div>

      {error ? (
        <Notice tone="danger" role="alert">
          <span className="font-medium text-ink">{error}</span>
        </Notice>
      ) : null}
      <div className="flex flex-wrap items-center gap-4">
        <Button onClick={() => void save()} loading={saving}>
          {saving ? t("saving") : t("save")}
        </Button>
        {saved ? (
          <span role="status" className="flex items-center gap-1.5 text-sm font-medium text-success">
            <span className="h-1.5 w-1.5 rounded-full bg-success" aria-hidden="true" />
            {t("saved")}
          </span>
        ) : null}
      </div>
    </div>
  );
}
