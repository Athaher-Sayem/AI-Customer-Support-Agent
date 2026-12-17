import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { AlertTriangle, FileText, Inbox, Lightbulb, Plus } from "lucide-react";
import { Button, Card, Input, Skeleton } from "@asc/design";
import { apiFetch } from "@/lib/api";
import { useBusiness, useBusinessId } from "@/lib/business";
import { OnboardingChecklist } from "@/components/OnboardingChecklist";

type Overview = {
  open_tickets: number;
  open_gaps: number;
  documents_ready: number;
  has_confirmed_connection: boolean;
  tested_bot: boolean;
  embed_copied: boolean;
  dismissed: boolean;
  checklist: { key: string; done: boolean }[];
};

export default function HomePage() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const businessId = useBusinessId();
  const { businesses, current, loading: businessesLoading, reload } = useBusiness();
  const [newName, setNewName] = useState("");
  const [createError, setCreateError] = useState("");
  const [creating, setCreating] = useState(false);

  const overviewQuery = useQuery({
    queryKey: ["overview", businessId],
    queryFn: () => apiFetch<Overview>("/api/v1/dashboard/overview/", { businessId }),
    enabled: Boolean(businessId),
  });

  const dismissMutation = useMutation({
    mutationFn: () =>
      apiFetch("/api/v1/dashboard/onboarding/actions/", {
        method: "POST",
        body: { action: "dismiss" },
        businessId,
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["overview", businessId] });
    },
  });

  const createBusiness = async (event: FormEvent) => {
    event.preventDefault();
    if (!newName.trim()) {
      setCreateError(t("invalidEmail"));
      return;
    }
    setCreating(true);
    setCreateError("");
    try {
      await apiFetch("/api/v1/businesses/", { method: "POST", body: { name: newName.trim() } });
      setNewName("");
      await reload();
      void queryClient.invalidateQueries();
    } catch {
      setCreateError(t("errorTitle"));
    } finally {
      setCreating(false);
    }
  };

  if (!businessesLoading && businesses.length === 0) {
    return (
      <section className="mx-auto max-w-xl">
        <Card>
          <h1 className="text-2xl font-semibold text-ink">{t("onboardingTitle")}</h1>
          <p className="mt-2 text-md text-ink-muted">{t("onboardingAddKnowledge")}</p>
          <form onSubmit={createBusiness} className="mt-4 flex flex-col gap-3 sm:flex-row">
            <label htmlFor="new-business" className="sr-only">
              {t("business")}
            </label>
            <Input
              id="new-business"
              value={newName}
              onChange={(event) => setNewName(event.target.value)}
              placeholder={t("business")}
            />
            <Button type="submit" loading={creating}>
              <Plus aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
              {t("onboardingTitle")}
            </Button>
          </form>
          {createError ? (
            <p role="alert" className="mt-2 text-sm text-danger">
              {createError}
            </p>
          ) : null}
        </Card>
      </section>
    );
  }

  if (overviewQuery.isLoading) {
    return (
      <section className="space-y-4" aria-label={t("loading")}>
        <Skeleton className="h-28 w-full" />
        <div className="grid gap-4 sm:grid-cols-3">
          <Skeleton className="h-24" />
          <Skeleton className="h-24" />
          <Skeleton className="h-24" />
        </div>
      </section>
    );
  }

  if (overviewQuery.isError || !overviewQuery.data) {
    return (
      <Card role="alert" className="mx-auto max-w-lg text-center">
        <AlertTriangle aria-hidden="true" className="mx-auto mb-2 h-6 w-6 text-danger" strokeWidth={1.75} />
        <h1 className="text-xl font-semibold text-ink">{t("errorTitle")}</h1>
        <p className="mt-1 text-sm text-ink-muted">{t("loadFailed")}</p>
        <Button className="mt-4" onClick={() => void overviewQuery.refetch()}>
          {t("retry")}
        </Button>
      </Card>
    );
  }

  const overview = overviewQuery.data;
  const allDone = overview.checklist.every((item) => item.done);
  const canDismiss = !current || current.role === "owner";

  return (
    <section className="mx-auto max-w-5xl space-y-6">
      {!overview.dismissed && !allDone ? (
        <OnboardingChecklist
          checklist={overview.checklist}
          onDismiss={() => dismissMutation.mutate()}
          canDismiss={canDismiss}
        />
      ) : null}

      <div>
        <h1 className="text-2xl font-semibold text-ink">{t("home")}</h1>
        <p className="mt-1 text-md text-ink-muted">{t("appName")}</p>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <div className="flex items-center justify-between">
            <span className="text-sm font-medium text-ink-muted">{t("openTickets")}</span>
            <Inbox aria-hidden="true" className="h-5 w-5 text-primary" strokeWidth={1.75} />
          </div>
          <p className="nums mt-2 text-3xl font-semibold text-ink">{overview.open_tickets}</p>
          <Link to="/inbox" className="mt-2 inline-block text-sm font-medium text-primary hover:underline">
            {t("viewAll")}
          </Link>
        </Card>
        <Card>
          <div className="flex items-center justify-between">
            <span className="text-sm font-medium text-ink-muted">{t("openGaps")}</span>
            <Lightbulb aria-hidden="true" className="h-5 w-5 text-accent" strokeWidth={1.75} />
          </div>
          <p className="nums mt-2 text-3xl font-semibold text-ink">{overview.open_gaps}</p>
          <Link
            to="/knowledge-gaps"
            className="mt-2 inline-block text-sm font-medium text-primary hover:underline"
          >
            {t("viewAll")}
          </Link>
        </Card>
        <Card>
          <div className="flex items-center justify-between">
            <span className="text-sm font-medium text-ink-muted">{t("documentsReady")}</span>
            <FileText aria-hidden="true" className="h-5 w-5 text-info" strokeWidth={1.75} />
          </div>
          <p className="nums mt-2 text-3xl font-semibold text-ink">{overview.documents_ready}</p>
          <Link to="/knowledge" className="mt-2 inline-block text-sm font-medium text-primary hover:underline">
            {t("viewAll")}
          </Link>
        </Card>
      </div>
    </section>
  );
}
