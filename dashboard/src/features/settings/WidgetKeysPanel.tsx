import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { Copy, Eye, EyeOff, Plus, RotateCw, X } from "lucide-react";
import { Badge, Button, Card, Input, Label, Modal, Skeleton } from "@asc/design";
import {
  listWidgetKeys,
  markEmbedCopied,
  rotateWidgetKey,
  updateWidgetKeyDomains,
  type WidgetKeyRow,
} from "@/api/settings";

const DOMAIN_RE =
  /^(localhost|(?:\d{1,3}\.){3}\d{1,3}|[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+)$/;

export default function WidgetKeysPanel() {
  const { t } = useTranslation();
  const [keys, setKeys] = useState<WidgetKeyRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [revealed, setRevealed] = useState<Set<number>>(new Set());
  const [domains, setDomains] = useState<Record<number, string[]>>({});
  const [draft, setDraft] = useState<Record<number, string>>({});
  const [domainError, setDomainError] = useState<Record<number, string>>({});
  const [savingId, setSavingId] = useState<number | null>(null);
  const [rotateTarget, setRotateTarget] = useState<WidgetKeyRow | null>(null);
  const [rotating, setRotating] = useState(false);

  const applyKeys = (rows: WidgetKeyRow[]) => {
    setKeys(rows);
    setDomains(Object.fromEntries(rows.map((row) => [row.id, [...row.allowed_domains]])));
  };

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      applyKeys(await listWidgetKeys());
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

  if (loading) {
    return (
      <Card aria-busy="true">
        <Skeleton className="h-6 w-48" />
        <Skeleton className="mt-4 h-32 w-full" />
      </Card>
    );
  }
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

  const snippetFor = (key: WidgetKeyRow) => {
    const origin = typeof window !== "undefined" ? window.location.origin : "";
    return `<script src="${origin}/widget.js" data-key="${key.public_key}" async></script>`;
  };

  const copySnippet = async (key: WidgetKeyRow) => {
    const snippet = snippetFor(key);
    try {
      await navigator.clipboard?.writeText(snippet);
    } catch {
      // clipboard may be unavailable; still mark onboarding step
    }
    try {
      await markEmbedCopied();
    } catch {
      // non-blocking
    }
    toast.success(t("copied"));
  };

  const addDomain = (keyId: number) => {
    const raw = (draft[keyId] ?? "").trim().toLowerCase();
    if (!DOMAIN_RE.test(raw)) {
      setDomainError((previous) => ({ ...previous, [keyId]: t("invalidDomain") }));
      return;
    }
    setDomainError((previous) => ({ ...previous, [keyId]: "" }));
    setDomains((previous) => {
      const current = previous[keyId] ?? [];
      if (current.includes(raw)) return previous;
      return { ...previous, [keyId]: [...current, raw] };
    });
    setDraft((previous) => ({ ...previous, [keyId]: "" }));
  };

  const removeDomain = (keyId: number, domain: string) => {
    setDomains((previous) => ({
      ...previous,
      [keyId]: (previous[keyId] ?? []).filter((item) => item !== domain),
    }));
  };

  const saveDomains = async (keyId: number) => {
    setSavingId(keyId);
    try {
      const updated = await updateWidgetKeyDomains(keyId, domains[keyId] ?? []);
      setKeys((previous) => previous.map((row) => (row.id === keyId ? updated : row)));
      toast.success(t("keysSaved"));
    } catch (err) {
      toast.error(err instanceof Error ? err.message : t("loadFailed"));
    } finally {
      setSavingId(null);
    }
  };

  const confirmRotate = async () => {
    if (!rotateTarget) return;
    setRotating(true);
    try {
      const created = await rotateWidgetKey(rotateTarget.id);
      const oldId = rotateTarget.id;
      setKeys((previous) => [
        ...previous.map((row) => (row.id === oldId ? { ...row, is_active: false } : row)),
        created,
      ]);
      setDomains((previous) => ({ ...previous, [created.id]: [...created.allowed_domains] }));
      setRevealed((previous) => new Set(previous).add(created.id));
      setRotateTarget(null);
      toast.success(t("rotateDone"));
    } catch (err) {
      toast.error(err instanceof Error ? err.message : t("loadFailed"));
    } finally {
      setRotating(false);
    }
  };

  return (
    <div className="space-y-4">
      {keys.map((key) => {
        const isRevealed = revealed.has(key.id);
        return (
          <Card key={key.id} className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-base font-semibold text-ink">{t("keysTitle")}</h3>
              <Badge variant={key.is_active ? "success" : "outline"}>
                {key.is_active ? t("statusConfirmed") : t("failed")}
              </Badge>
            </div>
            <div>
              <Label htmlFor={`public-key-${key.id}`}>{t("widgetKeyLabel")}</Label>
              <div className="flex flex-wrap items-center gap-2">
                <Input
                  id={`public-key-${key.id}`}
                  readOnly
                  value={isRevealed ? key.public_key : "•".repeat(24)}
                  className="max-w-md font-mono text-sm"
                />
                <Button
                  variant="ghost"
                  size="icon"
                  aria-label={isRevealed ? t("hideKey") : t("revealKey")}
                  onClick={() =>
                    setRevealed((previous) => {
                      const next = new Set(previous);
                      if (next.has(key.id)) next.delete(key.id);
                      else next.add(key.id);
                      return next;
                    })
                  }
                >
                  {isRevealed ? (
                    <EyeOff aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
                  ) : (
                    <Eye aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
                  )}
                </Button>
              </div>
            </div>
            <div>
              <p className="mb-1 text-sm font-medium text-ink">{t("embedSnippet")}</p>
              <div className="flex flex-wrap items-start gap-2">
                <pre
                  data-testid={`embed-snippet-${key.id}`}
                  className="min-w-0 flex-1 overflow-x-auto rounded-control border border-line bg-canvas px-3 py-2 text-xs text-ink"
                >
                  <code>{snippetFor(key)}</code>
                </pre>
                <Button variant="outline" size="sm" onClick={() => void copySnippet(key)}>
                  <Copy aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
                  {t("copySnippet")}
                </Button>
              </div>
            </div>
            <div className="space-y-2">
              <p className="text-sm font-medium text-ink">{t("allowedDomains")}</p>
              <p className="text-xs text-ink-muted">{t("allowedDomainsHint")}</p>
              <div className="flex flex-wrap gap-2">
                {(domains[key.id] ?? []).map((domain) => (
                  <span
                    key={domain}
                    className="inline-flex items-center gap-1 rounded-full border border-line bg-surface px-3 py-1 text-xs text-ink"
                  >
                    {domain}
                    <button
                      type="button"
                      aria-label={`${t("remove")} ${domain}`}
                      onClick={() => removeDomain(key.id, domain)}
                      className="flex h-6 w-6 items-center justify-center rounded-full hover:bg-primary-soft"
                    >
                      <X aria-hidden="true" className="h-3.5 w-3.5" strokeWidth={1.75} />
                    </button>
                  </span>
                ))}
              </div>
              <div className="flex flex-wrap items-start gap-2">
                <div className="min-w-[220px] flex-1">
                  <Label htmlFor={`domain-draft-${key.id}`} className="sr-only">
                    {t("addDomain")}
                  </Label>
                  <Input
                    id={`domain-draft-${key.id}`}
                    placeholder={t("domainPlaceholder")}
                    value={draft[key.id] ?? ""}
                    onChange={(event) =>
                      setDraft((previous) => ({ ...previous, [key.id]: event.target.value }))
                    }
                  />
                  {domainError[key.id] ? (
                    <p role="alert" className="mt-1 text-xs text-danger">
                      {domainError[key.id]}
                    </p>
                  ) : null}
                </div>
                <Button variant="outline" size="sm" onClick={() => addDomain(key.id)}>
                  <Plus aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
                  {t("addDomain")}
                </Button>
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button
                variant="outline"
                size="sm"
                loading={savingId === key.id}
                onClick={() => void saveDomains(key.id)}
              >
                {t("save")}
              </Button>
              <Button variant="outline" size="sm" onClick={() => setRotateTarget(key)}>
                <RotateCw aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
                {t("rotateKey")}
              </Button>
            </div>
          </Card>
        );
      })}

      <Modal
        open={Boolean(rotateTarget)}
        onClose={() => setRotateTarget(null)}
        title={t("rotateConfirmTitle")}
        footer={
          <>
            <Button variant="outline" onClick={() => setRotateTarget(null)}>
              {t("cancel")}
            </Button>
            <Button loading={rotating} onClick={() => void confirmRotate()}>
              {t("rotate")}
            </Button>
          </>
        }
      >
        <p className="text-sm text-ink-muted">{t("rotateConfirmBody")}</p>
      </Modal>
    </div>
  );
}
