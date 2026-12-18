import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { Copy, Eye, EyeOff, Plus, RotateCw, X } from "lucide-react";
import { Badge, Button, CodeBlock, Input, Label, Modal, Notice, Skeleton } from "@asc/design";
import {
  listWidgetKeys,
  markEmbedCopied,
  rotateWidgetKey,
  updateWidgetKeyDomains,
  type WidgetKeyRow,
} from "@/api/settings";

const DOMAIN_RE =
  /^(localhost|(?:\d{1,3}\.){3}\d{1,3}|[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+)$/;

function StepRule({ step }: { step: string }) {
  return (
    <div className="flex items-center gap-2 border-b border-line pb-2.5">
      <span className="h-1.5 w-1.5 shrink-0 rounded-xs bg-accent" aria-hidden="true" />
      <span className="font-mono text-[10px] font-medium tracking-[0.08em] text-ink-muted">{step}</span>
      <span className="h-px flex-1 bg-line" aria-hidden="true" />
    </div>
  );
}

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
      <div className="space-y-5 rounded-card border border-line bg-surface p-6" aria-busy="true">
        <Skeleton className="h-5 w-40" />
        <Skeleton className="h-11 w-full" />
        <Skeleton className="h-14 w-full" />
      </div>
    );
  }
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
    <div className="space-y-5">
      {keys.map((key) => {
        const isRevealed = revealed.has(key.id);
        return (
          <article
            key={key.id}
            className="overflow-hidden rounded-card border border-line bg-surface"
          >
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line bg-canvas px-5 py-3.5 sm:px-6">
              <div className="flex min-w-0 items-center gap-2.5">
                <h3 className="truncate font-display text-base font-semibold text-ink">
                  {key.name || t("keysTitle")}
                </h3>
                <Badge variant={key.is_active ? "success" : "outline"}>
                  {key.is_active ? t("statusConfirmed") : t("failed")}
                </Badge>
              </div>
              <span className="nums font-mono text-[10px] text-ink-muted">#{key.id}</span>
            </div>

            <div className="space-y-5 p-5 sm:p-6">
              <section className="space-y-3">
                <StepRule step="01" />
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
                      variant="outline"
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
              </section>

              <section className="space-y-3">
                <StepRule step="02" />
                <div>
                  <p className="mb-1.5 text-sm font-medium text-ink">{t("embedSnippet")}</p>
                  <div className="flex flex-wrap items-start gap-2">
                    <CodeBlock
                      data-testid={`embed-snippet-${key.id}`}
                      className="min-w-0 flex-1 rounded-control border border-line bg-sunken px-3 py-2.5 text-xs text-ink"
                    >
                      <code>{snippetFor(key)}</code>
                    </CodeBlock>
                    <Button variant="outline" size="sm" onClick={() => void copySnippet(key)}>
                      <Copy aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
                      {t("copySnippet")}
                    </Button>
                  </div>
                </div>
              </section>

              <section className="space-y-3">
                <StepRule step="03" />
                <div className="space-y-3">
                  <div>
                    <p className="text-sm font-medium text-ink">{t("allowedDomains")}</p>
                    <p className="mt-0.5 text-xs text-ink-muted">{t("allowedDomainsHint")}</p>
                  </div>
                  {(domains[key.id] ?? []).length > 0 ? (
                    <ul className="divide-y divide-line overflow-hidden rounded-control border border-line">
                      {(domains[key.id] ?? []).map((domain) => (
                        <li
                          key={domain}
                          className="flex items-center justify-between gap-3 bg-canvas px-3 py-1.5"
                        >
                          <span className="truncate font-mono text-xs text-ink">{domain}</span>
                          <button
                            type="button"
                            aria-label={`${t("remove")} ${domain}`}
                            onClick={() => removeDomain(key.id, domain)}
                            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-control text-ink-muted transition-colors duration-fast hover:bg-sunken hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                          >
                            <X aria-hidden="true" className="h-3.5 w-3.5" strokeWidth={1.75} />
                          </button>
                        </li>
                      ))}
                    </ul>
                  ) : null}
                  <div className="flex flex-wrap items-start gap-2">
                    <div className="min-w-[220px] flex-1">
                      <Label htmlFor={`domain-draft-${key.id}`} className="sr-only">
                        {t("addDomain")}
                      </Label>
                      <Input
                        id={`domain-draft-${key.id}`}
                        placeholder={t("domainPlaceholder")}
                        className="font-mono text-sm"
                        value={draft[key.id] ?? ""}
                        aria-invalid={domainError[key.id] ? true : undefined}
                        onChange={(event) =>
                          setDraft((previous) => ({ ...previous, [key.id]: event.target.value }))
                        }
                      />
                      {domainError[key.id] ? (
                        <p role="alert" className="mt-1.5 text-xs text-danger">
                          {domainError[key.id]}
                        </p>
                      ) : null}
                    </div>
                    <Button variant="outline" size="sm" className="min-h-11" onClick={() => addDomain(key.id)}>
                      <Plus aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
                      {t("addDomain")}
                    </Button>
                  </div>
                </div>
              </section>
            </div>

            <div className="flex flex-wrap items-center gap-2 border-t border-line bg-canvas px-5 py-3.5 sm:px-6">
              <Button
                variant="outline"
                size="sm"
                className="min-h-10"
                loading={savingId === key.id}
                onClick={() => void saveDomains(key.id)}
              >
                {t("save")}
              </Button>
              <Button
                variant="ghost"
                size="sm"
                className="min-h-10"
                onClick={() => setRotateTarget(key)}
              >
                <RotateCw aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
                {t("rotateKey")}
              </Button>
            </div>
          </article>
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
        <p className="text-sm leading-relaxed text-ink-muted">{t("rotateConfirmBody")}</p>
      </Modal>
    </div>
  );
}
