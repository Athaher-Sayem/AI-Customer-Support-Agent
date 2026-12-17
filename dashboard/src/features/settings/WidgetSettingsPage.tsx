import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { meetsContrast } from "@asc/design";
import { Button, Card, Input, Label, Select, Skeleton } from "@asc/design";
import {
  getWidgetSettings,
  patchWidgetSettings,
  uploadLogo,
  type WidgetSettings,
} from "@/api/settings";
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

export default function WidgetSettingsPage() {
  const { t } = useTranslation();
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
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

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
      <Card aria-busy="true">
        <Skeleton className="h-6 w-40" />
        <Skeleton className="mt-4 h-40 w-full" />
      </Card>
    );
  }
  if (loadError) {
    return (
      <div role="alert" className="rounded-card border border-danger bg-surface p-6">
        <p className="text-sm text-ink">{loadError}</p>
        <Button className="mt-3" variant="outline" onClick={() => void load()}>
          {t("retry")}
        </Button>
      </div>
    );
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[1.1fr_0.9fr]">
      <div className="space-y-5">
        <Card className="space-y-4">
          <div>
            <Label htmlFor="settings-brand-color">{t("brandColor")}</Label>
            <Input
              id="settings-brand-color"
              value={settings.brand_color}
              maxLength={7}
              aria-invalid={!colorValid ? true : undefined}
              aria-describedby={!colorValid ? "brand-color-error" : undefined}
              onChange={(event) => update({ brand_color: event.target.value })}
            />
            {!colorValid ? (
              <p id="brand-color-error" role="alert" className="mt-1 text-sm text-danger">
                {t("brandColorInvalid")}
              </p>
            ) : null}
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <Label htmlFor="settings-greeting-en">{t("greetingEn")}</Label>
              <Input
                id="settings-greeting-en"
                value={settings.widget_greeting_en}
                maxLength={255}
                onChange={(event) => update({ widget_greeting_en: event.target.value })}
              />
            </div>
            <div>
              <Label htmlFor="settings-greeting-bn">{t("greetingBn")}</Label>
              <Input
                id="settings-greeting-bn"
                value={settings.widget_greeting_bn}
                maxLength={255}
                onChange={(event) => update({ widget_greeting_bn: event.target.value })}
              />
            </div>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <QuickReplyEditor
              language="en"
              items={settings.quick_replies.en}
              disabled={saving}
              onChange={(items) => update({ quick_replies: { ...settings.quick_replies, en: items } })}
            />
            <QuickReplyEditor
              language="bn"
              items={settings.quick_replies.bn}
              disabled={saving}
              onChange={(items) => update({ quick_replies: { ...settings.quick_replies, bn: items } })}
            />
          </div>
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
          <label className="flex min-h-11 items-center gap-2 text-sm text-ink">
            <input
              type="checkbox"
              checked={settings.powered_by}
              onChange={(event) => update({ powered_by: event.target.checked })}
            />
            {t("poweredBy")}
          </label>
        </Card>

        <Card className="space-y-3">
          <div>
            <Label htmlFor="settings-logo">{t("logoTitle")}</Label>
            <p className="mb-2 text-xs text-ink-muted">{t("logoHint")}</p>
            <div className="flex flex-wrap items-center gap-3">
              {settings.logo_url ? (
                <img
                  src={settings.logo_url}
                  alt=""
                  className="h-12 w-12 rounded-control border border-line object-cover"
                />
              ) : null}
              <input
                id="settings-logo"
                type="file"
                accept="image/png,image/jpeg,image/webp"
                disabled={uploading}
                onChange={(event) => void onLogoFile(event.target.files?.[0])}
                className="text-sm text-ink"
              />
              <span className="text-xs text-ink-muted">
                {uploading ? t("saving") : t("logoUpload")}
              </span>
            </div>
            {logoError ? (
              <p role="alert" className="mt-2 text-sm text-danger">
                {logoError}
              </p>
            ) : null}
          </div>
        </Card>

        <div className="flex items-center gap-3">
          <Button onClick={() => void save()} loading={saving} disabled={!colorValid}>
            {saving ? t("saving") : t("save")}
          </Button>
          {saved ? (
            <span role="status" className="text-sm text-success">
              {t("saved")}
            </span>
          ) : null}
        </div>
      </div>

      <div className="space-y-3 lg:sticky lg:top-24 lg:self-start">
        <div className="flex items-center justify-center gap-2" role="group" aria-label={t("previewLanguage")}>
          <Button
            size="sm"
            variant={previewLang === "en" ? "primary" : "outline"}
            aria-pressed={previewLang === "en"}
            onClick={() => setPreviewLang("en")}
          >
            EN
          </Button>
          <Button
            size="sm"
            variant={previewLang === "bn" ? "primary" : "outline"}
            aria-pressed={previewLang === "bn"}
            onClick={() => setPreviewLang("bn")}
          >
            বাংলা
          </Button>
        </div>
        <WidgetPreview settings={settings} language={previewLang} />
      </div>
    </div>
  );
}
