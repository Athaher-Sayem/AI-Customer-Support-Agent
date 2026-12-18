import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { ShieldCheck } from "lucide-react";
import {
  Button,
  Input,
  Label,
  Notice,
  SegmentedControl,
  Select,
  Skeleton,
  Switch,
  meetsContrast,
} from "@asc/design";
import {
  getWidgetSettings,
  patchWidgetSettings,
  uploadLogo,
  type WidgetSettings,
} from "@/api/settings";
import { useBusinessId } from "@/lib/business";
import QuickReplyEditor from "./QuickReplyEditor";
import WidgetPreview, { HEX_COLOR_RE } from "./WidgetPreview";

const ALLOWED_LOGO_TYPES = ["image/png", "image/jpeg", "image/webp"];
const MAX_LOGO_BYTES = 512 * 1024;

const DEFAULT_SETTINGS: WidgetSettings = {
  brand_color: "",
  logo_url: "",
  widget_greeting_en: "Hi! How can I help you today?",
  widget_greeting_bn: "আসসালামু আলাইকুম! কীভাবে সাহায্য করতে পারি?",
  quick_replies: { en: [], bn: [] },
  launcher_position: "right",
  launcher_shape: "circle",
  powered_by: true,
};

function SectionRule({ step }: { step: string }) {
  return (
    <div className="flex items-center gap-2 border-b border-line pb-3">
      <span className="h-1.5 w-1.5 shrink-0 rounded-xs bg-accent" aria-hidden="true" />
      <span className="font-mono text-[10px] font-medium tracking-[0.08em] text-ink-muted">{step}</span>
      <span className="h-px flex-1 bg-line" aria-hidden="true" />
    </div>
  );
}

export default function WidgetSettingsPage() {
  const { t } = useTranslation();
  const businessId = useBusinessId();
  const [settings, setSettings] = useState<WidgetSettings>(DEFAULT_SETTINGS);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [previewLang, setPreviewLang] = useState<"en" | "bn">("en");
  const [logoError, setLogoError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  const load = async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const data = await getWidgetSettings();
      setSettings({ ...DEFAULT_SETTINGS, ...data });
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : t("loadFailed"));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (businessId) void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [businessId]);

  const colorValid = HEX_COLOR_RE.test(settings.brand_color) && meetsContrast(settings.brand_color);
  const update = (patch: Partial<WidgetSettings>) => {
    setSaved(false);
    setSettings((previous) => ({ ...previous, ...patch }));
  };

  const onLogoFile = async (file: File | undefined) => {
    if (!file) return;
    setLogoError(null);
    if (!ALLOWED_LOGO_TYPES.includes(file.type) || file.size > MAX_LOGO_BYTES) {
      setLogoError(t("logoInvalid"));
      return;
    }
    setUploading(true);
    try {
      const result = await uploadLogo(file);
      update({ logo_url: result.logo_url });
    } catch (err) {
      setLogoError(err instanceof Error ? err.message : t("logoInvalid"));
    } finally {
      setUploading(false);
    }
  };

  const save = async () => {
    if (!colorValid) return;
    setSaving(true);
    try {
      const payload: Partial<WidgetSettings> = {
        ...settings,
        quick_replies: {
          en: settings.quick_replies.en.map((item) => item.trim()).filter(Boolean),
          bn: settings.quick_replies.bn.map((item) => item.trim()).filter(Boolean),
        },
      };
      const updated = await patchWidgetSettings(payload);
      setSettings({ ...DEFAULT_SETTINGS, ...updated });
      setSaved(true);
      toast.success(t("saved"));
    } catch (err) {
      toast.error(err instanceof Error ? err.message : t("loadFailed"));
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_380px]" aria-busy="true">
        <div className="space-y-5 rounded-card border border-line bg-surface p-6">
          <Skeleton className="h-5 w-32" />
          <Skeleton className="h-11 w-full" />
          <div className="grid gap-4 sm:grid-cols-2">
            <Skeleton className="h-11 w-full" />
            <Skeleton className="h-11 w-full" />
          </div>
          <Skeleton className="h-28 w-full" />
        </div>
        <Skeleton className="h-[420px] w-full rounded-card" />
      </div>
    );
  }
  if (loadError) {
    return (
      <Notice tone="danger" role="alert">
        <p className="font-medium text-ink">{loadError}</p>
        <Button className="mt-3" variant="outline" size="sm" onClick={() => void load()}>
          {t("retry")}
        </Button>
      </Notice>
    );
  }

  return (
    <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_380px] lg:gap-10">
      <div className="min-w-0 space-y-5">
        <div className="overflow-hidden rounded-card border border-line bg-surface">
          <section className="space-y-4 p-5 sm:p-6">
            <SectionRule step="01" />
            <div>
              <Label htmlFor="settings-brand-color">{t("brandColor")}</Label>
              <div className="flex flex-wrap items-start gap-2">
                <span
                  aria-hidden="true"
                  className="flex h-11 w-11 shrink-0 items-center justify-center overflow-hidden rounded-control border border-line-strong bg-sunken"
                >
                  <span
                    className="h-full w-full"
                    style={{ backgroundColor: colorValid ? settings.brand_color : "var(--line-strong)" }}
                  />
                </span>
                <div className="min-w-[200px] flex-1">
                  <Input
                    id="settings-brand-color"
                    value={settings.brand_color}
                    maxLength={7}
                    spellCheck={false}
                    className="font-mono text-sm uppercase tracking-[0.04em]"
                    aria-invalid={!colorValid ? true : undefined}
                    aria-describedby={!colorValid ? "brand-color-error" : undefined}
                    onChange={(event) => update({ brand_color: event.target.value })}
                  />
                  {!colorValid ? (
                    <p id="brand-color-error" role="alert" className="mt-1.5 text-sm text-danger">
                      {t("brandColorInvalid")}
                    </p>
                  ) : (
                    <p className="mt-1.5 flex items-center gap-1.5 font-mono text-[10px] text-ink-muted">
                      <ShieldCheck aria-hidden="true" className="h-3.5 w-3.5 text-success" strokeWidth={1.75} />
                      WCAG AA · {settings.brand_color.toUpperCase()}
                    </p>
                  )}
                </div>
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <Label htmlFor="settings-greeting-en">{t("greetingEn")}</Label>
                <Input
                  id="settings-greeting-en"
                  lang="en"
                  value={settings.widget_greeting_en}
                  maxLength={255}
                  onChange={(event) => update({ widget_greeting_en: event.target.value })}
                />
              </div>
              <div>
                <Label htmlFor="settings-greeting-bn">{t("greetingBn")}</Label>
                <Input
                  id="settings-greeting-bn"
                  lang="bn"
                  value={settings.widget_greeting_bn}
                  maxLength={255}
                  onChange={(event) => update({ widget_greeting_bn: event.target.value })}
                />
              </div>
            </div>
          </section>

          <div className="border-t border-line bg-canvas">
            <section className="p-5 sm:p-6">
              <SectionRule step="02" />
              <div className="mt-4 grid gap-x-8 gap-y-6 sm:grid-cols-2 sm:divide-x sm:divide-line">
                <QuickReplyEditor
                  language="en"
                  items={settings.quick_replies.en}
                  disabled={saving}
                  onChange={(items) => update({ quick_replies: { ...settings.quick_replies, en: items } })}
                />
                <div className="sm:pl-8">
                  <QuickReplyEditor
                    language="bn"
                    items={settings.quick_replies.bn}
                    disabled={saving}
                    onChange={(items) => update({ quick_replies: { ...settings.quick_replies, bn: items } })}
                  />
                </div>
              </div>
            </section>
          </div>

          <section className="space-y-4 border-t border-line p-5 sm:p-6">
            <SectionRule step="03" />
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <Label htmlFor="settings-position">{t("launcherPosition")}</Label>
                <Select
                  id="settings-position"
                  value={settings.launcher_position}
                  onChange={(event) =>
                    update({ launcher_position: event.target.value as "right" | "left" })
                  }
                >
                  <option value="right">{t("positionRight")}</option>
                  <option value="left">{t("positionLeft")}</option>
                </Select>
              </div>
              <div>
                <Label htmlFor="settings-shape">{t("launcherShape")}</Label>
                <Select
                  id="settings-shape"
                  value={settings.launcher_shape}
                  onChange={(event) =>
                    update({
                      launcher_shape: event.target.value as "circle" | "rounded" | "square",
                    })
                  }
                >
                  <option value="circle">{t("shapeCircle")}</option>
                  <option value="rounded">{t("shapeRounded")}</option>
                  <option value="square">{t("shapeSquare")}</option>
                </Select>
              </div>
            </div>
            <div className="flex items-center justify-between gap-4 rounded-control border border-line bg-canvas px-4 py-3">
              <span className="text-sm font-medium text-ink">
                {t("poweredBy")}
              </span>
              <Switch
                checked={settings.powered_by}
                onChange={(checked) => update({ powered_by: checked })}
                label={t("poweredBy")}
              />
            </div>
          </section>

          <section className="space-y-3 border-t border-line p-5 sm:p-6">
            <SectionRule step="04" />
            <div>
              <Label htmlFor="settings-logo">{t("logoTitle")}</Label>
              <p className="mb-2 text-xs text-ink-muted">{t("logoHint")}</p>
              <div className="flex flex-wrap items-center gap-3 rounded-control border border-dashed border-line-strong bg-canvas px-3.5 py-3">
                {settings.logo_url ? (
                  <img
                    src={settings.logo_url}
                    alt=""
                    className="h-11 w-11 rounded-control border border-line object-cover"
                  />
                ) : (
                  <span
                    aria-hidden="true"
                    className="flex h-11 w-11 items-center justify-center rounded-control border border-line bg-surface font-display text-sm font-bold text-ink-muted"
                  >
                    {t("logoTitle").slice(0, 1)}
                  </span>
                )}
                <input
                  id="settings-logo"
                  type="file"
                  accept="image/png,image/jpeg,image/webp"
                  disabled={uploading}
                  onChange={(event) => void onLogoFile(event.target.files?.[0])}
                  className="min-w-0 flex-1 text-sm text-ink file:mr-3 file:min-h-9 file:cursor-pointer file:rounded-control file:border file:border-line-strong file:bg-surface file:px-3 file:text-sm file:font-medium file:text-ink"
                />
                <span className="font-mono text-[10px] text-ink-muted">
                  {uploading ? t("saving") : t("logoUpload")}
                </span>
              </div>
              {logoError ? (
                <p role="alert" className="mt-2 text-sm text-danger">
                  {logoError}
                </p>
              ) : null}
            </div>
          </section>
        </div>

        <div className="flex flex-wrap items-center gap-4">
          <Button onClick={() => void save()} loading={saving} disabled={!colorValid}>
            {saving ? t("saving") : t("save")}
          </Button>
          {saved ? (
            <span role="status" className="flex items-center gap-1.5 text-sm font-medium text-success">
              <span className="h-1.5 w-1.5 rounded-full bg-success" aria-hidden="true" />
              {t("saved")}
            </span>
          ) : null}
          <span className="ml-auto font-mono text-[10px] uppercase tracking-[0.06em] text-ink-muted">
            EN · বাংলা
          </span>
        </div>
      </div>

      <aside className="min-w-0 lg:sticky lg:top-24 lg:self-start" aria-label={t("previewTitle")}>
        <div className="mb-3 flex items-center justify-between gap-3">
          <span className="flex items-center gap-2 font-mono text-[11px] text-ink-muted">
            <span className="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden="true" />
            {t("previewTitle")}
          </span>
          <SegmentedControl<"en" | "bn">
            ariaLabel={t("previewLanguage")}
            value={previewLang}
            onChange={setPreviewLang}
            options={[
              { value: "en", label: "EN" },
              { value: "bn", label: "বাংলা" },
            ]}
          />
        </div>
        <WidgetPreview settings={settings} language={previewLang} />
        <p className="mt-3 text-center font-mono text-[10px] text-ink-muted">
          {settings.brand_color ? `${settings.brand_color} · ` : ""}
          {settings.launcher_position} · {settings.launcher_shape}
        </p>
      </aside>
    </div>
  );
}
