import { useTranslation } from "react-i18next";
import { Plug, RefreshCw } from "lucide-react";
import { Badge, Button, Card, EmptyState, Skeleton } from "@asc/design";
import type { ConnectionSummary } from "@/api/connections";
import { STATUS_LABEL_KEYS } from "@/api/connections";

function badgeVariant(status: ConnectionSummary["status"]) {
  if (status === "confirmed") return "success" as const;
  if (status === "failed") return "danger" as const;
  if (status === "mapping_ready") return "primary" as const;
  return "info" as const;
}

export default function ConnectionList({
  connections,
  loading,
  error,
  canManage,
  resyncingId,
  onRetry,
  onConnect,
  onOpen,
  onResync,
}: {
  connections: ConnectionSummary[];
  loading: boolean;
  error: string | null;
  canManage: boolean;
  resyncingId: number | null;
  onRetry: () => void;
  onConnect: () => void;
  onOpen: (id: number) => void;
  onResync: (id: number) => void;
}) {
  const { t, i18n } = useTranslation();
  const dateLocale = i18n.language === "bn" ? "bn-BD" : "en-US";

  if (loading) {
    return (
      <div className="space-y-3" aria-busy="true">
        <Skeleton className="h-24 w-full" />
        <Skeleton className="h-24 w-full" />
      </div>
    );
  }

  if (error) {
    return (
      <div role="alert" className="rounded-card border border-danger bg-surface p-6">
        <p className="text-base font-semibold text-ink">{t("errorTitle")}</p>
        <p className="mt-1 text-sm text-ink-muted">{error}</p>
        <Button className="mt-4" variant="outline" onClick={onRetry}>
          {t("retry")}
        </Button>
      </div>
    );
  }

  if (connections.length === 0) {
    return (
      <EmptyState
        icon={<Plug aria-hidden="true" className="h-8 w-8" strokeWidth={1.75} />}
        title={t("connectionsEmptyTitle")}
        description={t("connectionsEmptyBody")}
        action={
          canManage ? <Button onClick={onConnect}>{t("connectRepo")}</Button> : undefined
        }
      />
    );
  }

  return (
    <ul className="space-y-3">
      {connections.map((connection) => {
        const label = t(STATUS_LABEL_KEYS[connection.status] ?? "statusPending");
        return (
          <li key={connection.id}>
            <Card className="flex flex-wrap items-start justify-between gap-4">
              <div className="min-w-0 space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="break-all text-base font-semibold text-ink">
                    {connection.repo_url}
                  </h2>
                  <Badge variant={badgeVariant(connection.status)}>{label}</Badge>
                </div>
                <p className="text-sm text-ink-muted">
                  {t("branch")}: {connection.branch}
                  {connection.db_engine ? ` · ${connection.db_engine} / ${connection.db_name}` : ""}
                </p>
                {connection.error_message ? (
                  <p className="text-sm text-danger">{connection.error_message}</p>
                ) : null}
                {connection.last_synced_at ? (
                  <p className="text-xs text-ink-muted">
                    {t("lastSynced")}:{" "}
                    {new Intl.DateTimeFormat(dateLocale, {
                      dateStyle: "medium",
                      timeStyle: "short",
                    }).format(new Date(connection.last_synced_at))}
                  </p>
                ) : null}
              </div>
              {canManage ? (
                <div className="flex flex-wrap items-center gap-2">
                  <Button variant="outline" size="sm" onClick={() => onOpen(connection.id)}>
                    {connection.status === "mapping_ready" || connection.status === "failed"
                      ? t("stepReview")
                      : connection.status === "confirmed"
                        ? t("stepGoLive")
                        : t("statusPending")}
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    loading={resyncingId === connection.id}
                    onClick={() => onResync(connection.id)}
                  >
                    <RefreshCw aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
                    {resyncingId === connection.id ? t("resyncing") : t("resync")}
                  </Button>
                </div>
              ) : null}
            </Card>
          </li>
        );
      })}
    </ul>
  );
}
