import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { ArrowUpRight, AlertTriangle, Check, Plus } from "lucide-react";
import { Badge, Button, Card, Input, PageHeader, Skeleton } from "@asc/design";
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
  const navigate = useNavigate();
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
        <PageHeader title={t("onboardingTitle")} description={t("onboardingAddKnowledge")} />
        <Card className="mt-6">
          <form onSubmit={createBusiness} className="flex flex-col gap-3 sm:flex-row">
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
            <p role="alert" className="mt-3 text-sm text-danger">
              {createError}
            </p>
          ) : null}
        </Card>
      </section>
    );
  }

  if (overviewQuery.isLoading) {
    return (
      <section className="mx-auto max-w-6xl space-y-6" aria-label={t("loading")}>
        <Skeleton className="h-14 w-64" />
        <Skeleton className="h-40 w-full" />
        <div className="grid gap-6 lg:grid-cols-[1.4fr_0.6fr]">
          <Skeleton className="h-64" />
          <Skeleton className="h-64" />
        </div>
      </section>
    );
  }

  if (overviewQuery.isError || !overviewQuery.data) {
    return (
      <Card role="alert" className="mx-auto max-w-lg text-center">
        <AlertTriangle aria-hidden="true" className="mx-auto mb-2 h-6 w-6 text-danger" strokeWidth={1.75} />
        <h1 className="font-display text-xl font-semibold text-ink">{t("errorTitle")}</h1>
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
  const attention = [
    {
      key: "tickets",
      label: t("openTicketsLabel"),
      caption: t("inbox"),
      count: overview.open_tickets,
      to: "/inbox",
    },
    {
      key: "gaps",
      label: t("openGapsLabel"),
      caption: t("knowledgeGaps"),
      count: overview.open_gaps,
      to: "/knowledge-gaps",
    },
  ];
  const signals = [
    {
      key: "docs",
      label: t("documentsReadyShort"),
      value: String(overview.documents_ready),
      done: overview.documents_ready > 0,
    },
    { key: "store", label: t("connectionsReady"), done: overview.has_confirmed_connection },
    { key: "test", label: t("onboardingTestBot"), done: overview.tested_bot },
    { key: "widget", label: t("onboardingAddWidget"), done: overview.embed_copied },
  ];

  return (
    <section className="mx-auto max-w-6xl space-y-7">
      <PageHeader
        meta={
          <>
            <span className="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden="true" />
            <span>{current?.name ?? t("business")}</span>
          </>
        }
        title={t("home")}
        description={t("appName")}
        actions={
          <Button variant="outline" onClick={() => navigate("/inbox")}>
            {t("openInbox")}
          </Button>
        }
      />

      {!overview.dismissed && !allDone ? (
        <OnboardingChecklist
          checklist={overview.checklist}
          onDismiss={() => dismissMutation.mutate()}
          canDismiss={canDismiss}
        />
      ) : null}

      <div className="grid gap-6 lg:grid-cols-[1.4fr_0.6fr]">
        <section className="overflow-hidden rounded-card border border-line bg-surface" aria-labelledby="attention-title">
          <div className="flex items-center justify-between gap-3 border-b border-line px-6 py-4">
            <div>
              <h2 id="attention-title" className="font-display text-xl font-semibold tracking-tight text-ink">
                {t("attentionTitle")}
              </h2>
              <p className="mt-0.5 text-sm text-ink-muted">{t("attentionEmptyBody")}</p>
            </div>
            <span className="hidden font-mono text-[11px] text-ink-muted sm:inline">
              {attention.reduce((sum, item) => sum + item.count, 0)} TOTAL
            </span>
          </div>
          {attention.every((item) => item.count === 0) ? (
            <p className="px-6 py-10 text-sm text-ink-muted">{t("attentionEmpty")}</p>
          ) : (
            <ul className="divide-y divide-line">
              {attention.map((item, index) => (
                <li key={item.key}>
                  <Link
                    to={item.to}
                    className="group flex items-center gap-4 px-6 py-5 transition-colors duration-fast hover:bg-sunken"
                  >
                    <span className="hidden w-7 shrink-0 font-mono text-[11px] text-ink-muted sm:block">
                      {String(index + 1).padStart(2, "0")}
                    </span>
                    <span
                      className={`h-8 w-1 shrink-0 rounded-full ${item.count > 0 ? "bg-accent" : "bg-line"}`}
                      aria-hidden="true"
                    />
                    <span className="min-w-0 flex-1">
                      <span className="block font-display text-lg font-semibold text-ink">{item.label}</span>
                      <span className="mt-0.5 block text-sm text-ink-muted">{item.caption}</span>
                    </span>
                    <span className="nums font-display text-4xl font-bold leading-none tracking-tight text-ink">
                      {item.count}
                    </span>
                    <ArrowUpRight
                      aria-hidden="true"
                      className="h-4 w-4 shrink-0 text-ink-muted transition-transform duration-fast group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-ink"
                      strokeWidth={1.75}
                    />
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>

        <aside className="flex flex-col gap-6">
          <section className="rounded-card border border-line bg-surface p-6" aria-labelledby="signals-title">
            <div className="flex items-center justify-between gap-2">
              <h2 id="signals-title" className="font-display text-xl font-semibold tracking-tight text-ink">
                {t("atGlance")}
              </h2>
              <span className="font-mono text-[10px] text-ink-muted">LIVE</span>
            </div>
            <dl className="mt-4 divide-y divide-line text-sm">
              {signals.map((signal) => (
                <div key={signal.key} className="flex min-h-11 items-center justify-between gap-3 py-2">
                  <dt className="text-ink-muted">{signal.label}</dt>
                  <dd className="flex items-center gap-2 font-medium text-ink">
                    {signal.value !== undefined ? <span className="nums font-mono text-xs">{signal.value}</span> : null}
                    {signal.done ? (
                      <Badge variant="success">
                        <Check aria-hidden="true" className="h-3 w-3" strokeWidth={2} />
                        {t("ready")}
                      </Badge>
                    ) : (
                      <Badge variant="outline">{t("failed")}</Badge>
                    )}
                  </dd>
                </div>
              ))}
            </dl>
          </section>
        </aside>
      </div>
    </section>
  );
}
