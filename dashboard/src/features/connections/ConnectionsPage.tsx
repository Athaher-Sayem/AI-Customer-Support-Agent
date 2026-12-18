import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Plus } from "lucide-react";
import { toast } from "sonner";
import { Button, Notice, PageHeader } from "@asc/design";
import { useBusiness } from "@/lib/business";
import { listConnections, resyncConnection, type ConnectionSummary } from "@/api/connections";
import ConnectionList from "./ConnectionList";
import ConnectionWizard from "./ConnectionWizard";

export default function ConnectionsPage() {
  const { t } = useTranslation();
  const { current } = useBusiness();
  const canManage = current?.role === "owner";

  const [connections, setConnections] = useState<ConnectionSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [wizardOpen, setWizardOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [resyncingId, setResyncingId] = useState<number | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await listConnections();
      setConnections(Array.isArray(data) ? data : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("loadFailed"));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useEffect(() => {
    void load();
  }, [load]);

  const openWizard = (connectionId: number | null = null) => {
    setEditingId(connectionId);
    setWizardOpen(true);
  };

  const closeWizard = () => {
    setWizardOpen(false);
    setEditingId(null);
  };

  const handleResync = async (connectionId: number) => {
    setResyncingId(connectionId);
    try {
      await resyncConnection(connectionId);
      toast.success(t("resyncing"));
      await load();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : t("loadFailed"));
    } finally {
      setResyncingId(null);
    }
  };

  if (wizardOpen) {
    return (
      <section className="mx-auto max-w-5xl">
        <ConnectionWizard
          initialConnectionId={editingId}
          onClose={closeWizard}
          onChanged={() => {
            void load();
          }}
        />
      </section>
    );
  }

  return (
    <section className="mx-auto max-w-5xl space-y-6">
      <PageHeader
        meta={
          <>
            <span className="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden="true" />
            <span className="nums">{connections.length}</span>
            <span>· {t("connectionsTitle")}</span>
          </>
        }
        title={t("connectionsTitle")}
        description={t("connectionsSubtitle")}
        actions={
          canManage && !loading && connections.length > 0 ? (
            <Button onClick={() => openWizard(null)}>
              <Plus aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
              {t("connectRepo")}
            </Button>
          ) : undefined
        }
      />

      {!canManage ? <Notice tone="info">{t("readOnlyNotice")}</Notice> : null}

      <ConnectionList
        connections={connections}
        loading={loading}
        error={error}
        canManage={canManage}
        resyncingId={resyncingId}
        onRetry={() => {
          void load();
        }}
        onConnect={() => openWizard(null)}
        onOpen={(connectionId) => openWizard(connectionId)}
        onResync={(connectionId) => {
          void handleResync(connectionId);
        }}
      />
    </section>
  );
}
