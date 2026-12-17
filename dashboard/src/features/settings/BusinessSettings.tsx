import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { Button, Card, Input, Label, Select, Skeleton } from "@asc/design";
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
        <div role="alert" className="rounded-card border border-danger bg-surface p-6">
          <p className="text-sm">{error}</p>
          <Button className="mt-3" variant="outline" onClick={() => void load()}>
            {t("retry")}
          </Button>
        </div>
      );
    }
    return (
      <Card aria-busy="true">
        <Skeleton className="h-6 w-40" />
        <Skeleton className="mt-4 h-40 w-full" />
      </Card>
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
    <Card className="space-y-5">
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
            value={form.name_bn}
            onChange={(event) => update({ name_bn: event.target.value })}
          />
        </div>
        <div>
          <Label htmlFor="business-email">{t("escalationEmail")}</Label>
          <Input
            id="business-email"
            type="email"
            value={form.escalation_email}
            onChange={(event) => update({ escalation_email: event.target.value })}
          />
        </div>
      </div>

      <fieldset className="space-y-3">
        <legend className="text-base font-semibold text-ink">{t("hoursTitle")}</legend>
        <p className="text-xs text-ink-muted">{t("hoursHint")}</p>
        <div className="flex flex-wrap gap-3">
          {DAY_KEYS.map((key, day) => (
            <label key={key} className="flex min-h-11 items-center gap-2 text-sm text-ink">
              <input
                type="checkbox"
                checked={form.days.includes(day)}
                onChange={(event) => toggleDay(day, event.target.checked)}
              />
              {t(key)}
            </label>
          ))}
        </div>
        <div className="grid max-w-md gap-4 sm:grid-cols-2">
          <div>
            <Label htmlFor="hours-open">{t("openTime")}</Label>
            <Input
              id="hours-open"
              type="time"
              value={form.open}
              onChange={(event) => update({ open: event.target.value })}
            />
          </div>
          <div>
            <Label htmlFor="hours-close">{t("closeTime")}</Label>
            <Input
              id="hours-close"
              type="time"
              value={form.close}
              onChange={(event) => update({ close: event.target.value })}
            />
          </div>
        </div>
      </fieldset>

      <fieldset className="space-y-3">
        <legend className="text-base font-semibold text-ink">{t("languagesTitle")}</legend>
        <div className="flex flex-wrap gap-4">
          {["en", "bn"].map((lang) => (
            <label key={lang} className="flex min-h-11 items-center gap-2 text-sm text-ink">
              <input
                type="checkbox"
                checked={form.supported.includes(lang)}
                onChange={(event) => toggleLanguage(lang, event.target.checked)}
              />
              {lang === "bn" ? t("langBn") : t("langEn")}
            </label>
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

      {error ? (
        <p role="alert" className="rounded-card border border-danger bg-surface px-4 py-3 text-sm text-ink">
          {error}
        </p>
      ) : null}
      <div className="flex items-center gap-3">
        <Button onClick={() => void save()} loading={saving}>
          {saving ? t("saving") : t("save")}
        </Button>
        {saved ? (
          <span role="status" className="text-sm text-success">
            {t("saved")}
          </span>
        ) : null}
      </div>
    </Card>
  );
}
