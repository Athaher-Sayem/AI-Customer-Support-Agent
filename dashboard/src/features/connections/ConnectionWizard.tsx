import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { ArrowLeft, CheckCircle2, Circle, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { AlertCircle } from "lucide-react";
import { Button, Card, Input, Label, Select, Skeleton } from "@asc/design";
import { ApiError } from "@/lib/api";
import {
  ALL_CONCEPTS,
  REPO_URL_PATTERN,
  REQUIRED_CONCEPTS,
  STATUS_LABEL_KEYS,
  createConnection,
  getConnection,
  isActiveStatus,
  resyncConnection,
  saveConnectionMapping,
  confirmConnectionMapping,
  type ConnectionDetail,
  type MappingInput,
  type SchemaTable,
} from "@/api/connections";
import StackBadges from "./StackBadges";
import DbHealthCheck from "./DbHealthCheck";
import MappingTable from "./MappingTable";
import TestQuestionStep from "./TestQuestionStep";
import type { EditableMappingRow } from "./MappingRow";

type WizardStep = 0 | 1 | 2 | 3;

const STEP_LABEL_KEYS = ["stepRepository", "stepDatabase", "stepReview", "stepGoLive"];

const STATUS_ORDER = [
  "pending",
  "cloning",
  "detecting",
  "extracting",
  "introspecting",
  "merging",
  "proposing",
  "mapping_ready",
  "confirmed",
];

const SCAN_STEPS: Array<{ status: string; labelKey: string }> = [
  { status: "cloning", labelKey: "scanStepClone" },
  { status: "detecting", labelKey: "scanStepDetect" },
  { status: "extracting", labelKey: "scanStepExtract" },
  { status: "introspecting", labelKey: "scanStepIntrospect" },
  { status: "merging", labelKey: "scanStepMerge" },
  { status: "proposing", labelKey: "scanStepPropose" },
];

const POLL_INTERVAL_MS = 2000;

function tablesFromDetail(detail: ConnectionDetail | null): SchemaTable[] {
  return detail?.schema_snapshot?.canonical?.tables ?? [];
}

function buildRows(detail: ConnectionDetail): EditableMappingRow[] {
  const existing = new Map(detail.mappings.map((mapping) => [mapping.concept, mapping]));
  const concepts = [
    ...REQUIRED_CONCEPTS,
    ...ALL_CONCEPTS.filter(
      (concept) => !REQUIRED_CONCEPTS.includes(concept) && existing.has(concept),
    ),
  ];
  return concepts.map((concept) => {
    const mapping = existing.get(concept);
    return {
      concept,
      table_name: mapping?.table_name ?? "",
      column_name: mapping?.column_name ?? "",
      config: mapping?.config ?? {},
      confidence: mapping?.confidence ?? 0,
      needs_review: mapping?.needs_review ?? false,
      confirmed: mapping?.confirmed ?? false,
    };
  });
}

function scanStatuses(dbEngine: string) {
  return SCAN_STEPS.filter(
    (step) => step.status !== "introspecting" || Boolean(dbEngine),
  );
}

export default function ConnectionWizard({
  initialConnectionId = null,
  onClose,
  onChanged,
}: {
  initialConnectionId?: number | null;
  onClose: () => void;
  onChanged: () => void;
}) {
  const { t } = useTranslation();
  const [step, setStep] = useState<WizardStep>(initialConnectionId ? 2 : 0);

  const [repoUrl, setRepoUrl] = useState("");
  const [branch, setBranch] = useState("main");
  const [repoToken, setRepoToken] = useState("");
  const [repoError, setRepoError] = useState<string | null>(null);

  const [dbEngine, setDbEngine] = useState("");
  const [dbHost, setDbHost] = useState("");
  const [dbPort, setDbPort] = useState("");
  const [dbName, setDbName] = useState("");
  const [dbUser, setDbUser] = useState("");
  const [dbPassword, setDbPassword] = useState("");
  const [dbSchema, setDbSchema] = useState("");
  const [dbSslMode, setDbSslMode] = useState("");
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);

  const [connection, setConnection] = useState<ConnectionDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(Boolean(initialConnectionId));
  const [rows, setRows] = useState<EditableMappingRow[]>([]);
  const [mappingErrors, setMappingErrors] = useState<string[]>([]);
  const [saving, setSaving] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [retrying, setRetrying] = useState(false);

  const applyDetail = useCallback((detail: ConnectionDetail, forceRows = false) => {
    setConnection(detail);
    if (detail.status === "mapping_ready" || detail.status === "confirmed") {
      setRows((previous) => (forceRows || previous.length === 0 ? buildRows(detail) : previous));
    }
  }, []);

  useEffect(() => {
    if (!initialConnectionId) return;
    let cancelled = false;
    setDetailLoading(true);
    getConnection(initialConnectionId)
      .then((detail) => {
        if (cancelled) return;
        applyDetail(detail, true);
        setStep(detail.status === "confirmed" ? 3 : 2);
        setDetailLoading(false);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setCreateError(err instanceof Error ? err.message : t("loadFailed"));
        setDetailLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [initialConnectionId, applyDetail, t]);

  const connectionId = connection?.id ?? null;
  const connectionStatus = connection?.status ?? null;
  useEffect(() => {
    if (connectionId === null || connectionStatus === null || !isActiveStatus(connectionStatus)) {
      return;
    }
    const timer = window.setInterval(() => {
      getConnection(connectionId)
        .then((detail) => applyDetail(detail))
        .catch(() => undefined);
    }, POLL_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [connectionId, connectionStatus, applyDetail]);

  const submitRepo = (event: FormEvent) => {
    event.preventDefault();
    const cleaned = repoUrl.trim();
    if (!REPO_URL_PATTERN.test(cleaned)) {
      setRepoError(t("repoUrlInvalid"));
      return;
    }
    setRepoError(null);
    setRepoUrl(cleaned);
    setStep(1);
  };

  const startScan = async (event: FormEvent) => {
    event.preventDefault();
    setCreating(true);
    setCreateError(null);
    try {
      const summary = await createConnection({
        repo_url: repoUrl,
        branch: branch.trim() || "main",
        repo_token: repoToken,
        ...(dbEngine
          ? {
              db_engine: dbEngine,
              db_host: dbHost,
              db_port: dbPort ? Number(dbPort) : null,
              db_name: dbName,
              db_user: dbUser,
              db_password: dbPassword,
              db_schema: dbSchema,
              db_ssl_mode: dbSslMode,
            }
          : {}),
      });
      let detail: ConnectionDetail | null = null;
      try {
        detail = await getConnection(summary.id);
      } catch {
        detail = null;
      }
      if (detail) {
        applyDetail(detail, true);
      } else {
        setConnection({ ...(summary as ConnectionDetail), mappings: [] });
      }
      setStep(2);
      onChanged();
    } catch (err) {
      setCreateError(err instanceof Error ? err.message : t("loadFailed"));
    } finally {
      setCreating(false);
    }
  };

  const changeRow = (concept: string, patch: Partial<EditableMappingRow>) => {
    setRows((previous) =>
      previous.map((row) => (row.concept === concept ? { ...row, ...patch } : row)),
    );
  };

  const mappingPayload = (): MappingInput[] =>
    rows
      .filter((row) => row.table_name)
      .map((row) => ({
        concept: row.concept,
        table_name: row.table_name,
        column_name: row.column_name || "",
        config: row.config,
        confidence: row.confidence,
      }));

  const extractErrors = (err: unknown): string[] => {
    if (err instanceof ApiError && err.fields) {
      const raw = (err.fields as { errors?: unknown }).errors;
      if (Array.isArray(raw)) return raw.map((item) => String(item));
    }
    return [err instanceof Error ? err.message : t("loadFailed")];
  };

  const saveMapping = async () => {
    if (!connection) return;
    setSaving(true);
    setMappingErrors([]);
    try {
      const detail = await saveConnectionMapping(connection.id, mappingPayload());
      applyDetail(detail, true);
      toast.success(t("mappingSaved"));
    } catch (err) {
      setMappingErrors(extractErrors(err));
    } finally {
      setSaving(false);
    }
  };

  const confirmMapping = async () => {
    if (!connection) return;
    const missing = rows.filter(
      (row) => REQUIRED_CONCEPTS.includes(row.concept) && !row.table_name,
    );
    if (missing.length > 0) {
      setMappingErrors(
        missing.map((row) => `${row.concept}: ${t("mappingFixErrors")} ${t("concept")}`),
      );
      return;
    }
    setConfirming(true);
    setMappingErrors([]);
    try {
      const detail = await confirmConnectionMapping(connection.id);
      applyDetail(detail, true);
      toast.success(t("mappingConfirmed"));
      setStep(3);
      onChanged();
    } catch (err) {
      setMappingErrors(extractErrors(err));
    } finally {
      setConfirming(false);
    }
  };

  const retryScan = async () => {
    if (!connection) return;
    setRetrying(true);
    setCreateError(null);
    try {
      await resyncConnection(connection.id);
      const detail = await getConnection(connection.id);
      applyDetail(detail, true);
      onChanged();
    } catch (err) {
      setCreateError(err instanceof Error ? err.message : t("loadFailed"));
    } finally {
      setRetrying(false);
    }
  };

  const tables = tablesFromDetail(connection);
  const currentStatusIndex = connection ? STATUS_ORDER.indexOf(connection.status) : -1;
  const steps = scanStatuses(connection?.db_engine ?? "");

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <Button variant="ghost" size="sm" onClick={onClose} className="-ml-3">
            <ArrowLeft aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
            {t("back")}
          </Button>
          <h1 className="mt-2 font-display text-3xl font-bold tracking-[-0.03em] text-ink">{t("connectionsTitle")}</h1>
          <p className="mt-1 max-w-2xl text-sm text-ink-muted">{t("connectionsSubtitle")}</p>
        </div>
      </div>

      <ol className="grid overflow-hidden rounded-card border border-line bg-surface sm:grid-cols-4" aria-label={t("connectionsTitle")}>
        {STEP_LABEL_KEYS.map((labelKey, index) => (
          <li
            key={labelKey}
            aria-current={step === index ? "step" : undefined}
            className={`relative flex items-center gap-2.5 border-b border-line px-4 py-3 text-sm last:border-b-0 sm:border-b-0 sm:border-r sm:last:border-r-0 ${
              step === index ? "bg-canvas font-semibold text-ink" : "text-ink-muted"
            }`}
          >
            <span
              className={`nums flex h-6 w-6 shrink-0 items-center justify-center rounded-control font-mono text-[11px] ${
                step === index ? "bg-ink text-canvas" : "border border-line text-ink-muted"
              }`}
            >
              {String(index + 1).padStart(2, "0")}
            </span>
            {t(labelKey)}
            {step === index ? (
              <span className="absolute inset-x-0 bottom-0 h-0.5 bg-accent" aria-hidden="true" />
            ) : null}
          </li>
        ))}
      </ol>

      {step === 0 ? (
        <Card>
          <form onSubmit={submitRepo} className="space-y-4" noValidate>
            <div>
              <Label htmlFor="connection-repo-url">{t("repoUrl")}</Label>
              <Input
                id="connection-repo-url"
                name="repo_url"
                type="url"
                inputMode="url"
                autoComplete="off"
                placeholder={t("repoUrlHint")}
                value={repoUrl}
                aria-invalid={repoError ? true : undefined}
                aria-describedby={repoError ? "repo-url-error" : "repo-url-hint"}
                onChange={(event) => setRepoUrl(event.target.value)}
              />
              <p id="repo-url-hint" className="mt-1 text-xs text-ink-muted">
                {t("repoUrlHint")}
              </p>
              {repoError ? (
                <p id="repo-url-error" role="alert" className="mt-1 text-sm text-danger">
                  {repoError}
                </p>
              ) : null}
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <Label htmlFor="connection-branch">{t("branch")}</Label>
                <Input
                  id="connection-branch"
                  value={branch}
                  onChange={(event) => setBranch(event.target.value)}
                />
              </div>
              <div>
                <Label htmlFor="connection-token">{t("repoToken")}</Label>
                <Input
                  id="connection-token"
                  type="password"
                  autoComplete="off"
                  value={repoToken}
                  onChange={(event) => setRepoToken(event.target.value)}
                />
                <p className="mt-1 text-xs text-ink-muted">{t("repoTokenHint")}</p>
              </div>
            </div>
            <div className="flex justify-end">
              <Button type="submit">{t("continue")}</Button>
            </div>
          </form>
        </Card>
      ) : null}

      {step === 1 ? (
        <Card>
          <form onSubmit={startScan} className="space-y-4">
            <div>
              <h2 className="text-lg font-semibold text-ink">{t("stepDatabase")}</h2>
              <p className="mt-1 text-sm text-ink-muted">{t("dbReadOnlyHelper")}</p>
            </div>
            <div className="max-w-sm">
              <Label htmlFor="connection-db-engine">{t("dbEngine")}</Label>
              <Select
                id="connection-db-engine"
                value={dbEngine}
                onChange={(event) => setDbEngine(event.target.value)}
              >
                <option value="">{t("dbNone")}</option>
                <option value="postgresql">PostgreSQL</option>
                <option value="mysql">MySQL</option>
                <option value="mariadb">MariaDB</option>
                <option value="sqlite">SQLite</option>
              </Select>
              <p className="mt-1 text-xs text-ink-muted">{t("connectDatabaseHint")}</p>
            </div>
            {dbEngine ? (
              <div className="grid gap-4 sm:grid-cols-2">
                {dbEngine !== "sqlite" ? (
                  <>
                    <div>
                      <Label htmlFor="connection-db-host">{t("dbHost")}</Label>
                      <Input
                        id="connection-db-host"
                        value={dbHost}
                        onChange={(event) => setDbHost(event.target.value)}
                      />
                    </div>
                    <div>
                      <Label htmlFor="connection-db-port">{t("dbPort")}</Label>
                      <Input
                        id="connection-db-port"
                        inputMode="numeric"
                        value={dbPort}
                        onChange={(event) => setDbPort(event.target.value)}
                      />
                    </div>
                  </>
                ) : null}
                <div>
                  <Label htmlFor="connection-db-name">{t("dbName")}</Label>
                  <Input
                    id="connection-db-name"
                    value={dbName}
                    onChange={(event) => setDbName(event.target.value)}
                  />
                </div>
                {dbEngine !== "sqlite" ? (
                  <>
                    <div>
                      <Label htmlFor="connection-db-user">{t("dbUser")}</Label>
                      <Input
                        id="connection-db-user"
                        autoComplete="off"
                        value={dbUser}
                        onChange={(event) => setDbUser(event.target.value)}
                      />
                    </div>
                    <div>
                      <Label htmlFor="connection-db-password">{t("dbPassword")}</Label>
                      <Input
                        id="connection-db-password"
                        type="password"
                        autoComplete="off"
                        value={dbPassword}
                        onChange={(event) => setDbPassword(event.target.value)}
                      />
                    </div>
                    <div>
                      <Label htmlFor="connection-db-schema">{t("dbSchema")}</Label>
                      <Input
                        id="connection-db-schema"
                        value={dbSchema}
                        onChange={(event) => setDbSchema(event.target.value)}
                      />
                    </div>
                    <div>
                      <Label htmlFor="connection-db-ssl">{t("dbSslMode")}</Label>
                      <Input
                        id="connection-db-ssl"
                        value={dbSslMode}
                        onChange={(event) => setDbSslMode(event.target.value)}
                      />
                    </div>
                  </>
                ) : null}
              </div>
            ) : null}
            {createError ? (
              <p role="alert" className="rounded-card border border-danger bg-surface px-4 py-3 text-sm text-ink">
                {createError}
              </p>
            ) : null}
            <div className="flex flex-wrap justify-between gap-3">
              <Button variant="outline" onClick={() => setStep(0)}>
                {t("back")}
              </Button>
              <Button type="submit" loading={creating}>
                {creating ? t("startingScan") : t("startScan")}
              </Button>
            </div>
          </form>
        </Card>
      ) : null}

      {step === 2 ? (
        <div className="space-y-6">
          {detailLoading ? (
            <Card aria-busy="true">
              <Skeleton className="h-6 w-48" />
              <Skeleton className="mt-4 h-24 w-full" />
            </Card>
          ) : null}
          {createError ? (
            <div role="alert" className="rounded-card border border-danger bg-surface px-4 py-3 text-sm text-ink">
              <p className="font-semibold">{t("errorTitle")}</p>
              <p className="mt-1">{createError}</p>
              <Button className="mt-3" variant="outline" onClick={() => setCreateError(null)}>
                {t("retry")}
              </Button>
            </div>
          ) : null}
          {connection ? (
            <>
              {connection.status === "failed" ? (
                <div
                  role="alert"
                  className="rounded-card border-l-2 border-danger bg-danger-soft p-6 text-ink"
                >
                  <h2 className="flex items-center gap-2 font-display text-lg font-semibold text-ink">
                    <AlertCircle aria-hidden="true" className="h-5 w-5 text-danger" strokeWidth={1.75} />
                    {t("failedTitle")}
                  </h2>
                  <p className="mt-2 text-sm text-ink-muted">{connection.error_message}</p>
                  <Button className="mt-4" onClick={retryScan} loading={retrying}>
                    {t("retryScan")}
                  </Button>
                </div>
              ) : null}

              <Card className="space-y-5">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-4">
                  <div className="min-w-0">
                    <p className="font-mono text-[10px] text-ink-muted">02 / SOURCE</p>
                    <h2 className="mt-1 font-display text-xl font-bold tracking-tight text-ink">
                      {connection.status === "mapping_ready" || connection.status === "confirmed"
                        ? t("stackTitle")
                        : t("scanTitle")}
                    </h2>
                    <p className="mt-0.5 break-all font-mono text-[11px] text-ink-muted">
                      {connection.repo_url} · {connection.branch}
                    </p>
                  </div>
                  <span className="font-mono text-[11px] font-medium text-ink-muted" aria-live="polite">
                    {t(STATUS_LABEL_KEYS[connection.status] ?? "statusPending")}
                  </span>
                </div>
                <ol className="grid overflow-hidden rounded-control border border-line sm:grid-cols-2">
                  {steps.map((scanStep) => {
                    const stepIndex = STATUS_ORDER.indexOf(scanStep.status);
                    const done =
                      currentStatusIndex > stepIndex ||
                      connection.status === "mapping_ready" ||
                      connection.status === "confirmed";
                    const active =
                      currentStatusIndex === stepIndex &&
                      isActiveStatus(connection.status);
                    return (
                      <li
                        key={scanStep.status}
                        className={`flex items-center gap-2.5 border-b border-line px-3.5 py-2.5 text-sm even:border-r sm:[&:nth-last-child(-n+2)]:border-b-0 ${
                          active ? "bg-canvas font-medium text-ink" : "text-ink-muted"
                        }`}
                      >
                        {done ? (
                          <CheckCircle2
                            aria-hidden="true"
                            className="h-4 w-4 shrink-0 text-success"
                            strokeWidth={1.75}
                          />
                        ) : active ? (
                          <Loader2
                            aria-hidden="true"
                            className="h-4 w-4 shrink-0 animate-spin"
                            strokeWidth={1.75}
                          />
                        ) : (
                          <Circle
                            aria-hidden="true"
                            className="h-4 w-4 shrink-0 text-ink-muted"
                            strokeWidth={1.75}
                          />
                        )}
                        <span>{t(scanStep.labelKey)}</span>
                        <span className="sr-only">
                          {done ? "done" : active ? "in progress" : "pending"}
                        </span>
                      </li>
                    );
                  })}
                </ol>
                {connection.stack_report?.language ? (
                  <StackBadges report={connection.stack_report} />
                ) : null}
                {connection.db_engine ? (
                  <DbHealthCheck
                    hasWriteAccess={connection.has_write_access}
                    warning={connection.write_access_warning}
                  />
                ) : null}
                {isActiveStatus(connection.status) ? (
                  <div className="space-y-2" aria-busy="true">
                    <Skeleton className="h-4 w-full" />
                    <Skeleton className="h-4 w-2/3" />
                  </div>
                ) : null}
              </Card>

              {connection.status === "mapping_ready" ? (
                <MappingTable
                  rows={rows}
                  tables={tables}
                  errors={mappingErrors}
                  saving={saving}
                  confirming={confirming}
                  disabled={false}
                  onChange={changeRow}
                  onSave={saveMapping}
                  onConfirm={confirmMapping}
                />
              ) : null}
            </>
          ) : null}
        </div>
      ) : null}

      {step === 3 ? <TestQuestionStep onDone={() => { onChanged(); onClose(); }} /> : null}
    </div>
  );
}
