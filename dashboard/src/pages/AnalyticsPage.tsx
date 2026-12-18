import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { BarChart3, MessageSquarePlus } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Button, Card, EmptyState, PageHeader, SegmentedControl, Skeleton } from "@asc/design";
import { apiFetch } from "@/lib/api";
import { useBusinessId } from "@/lib/business";

type RangeKey = "7d" | "30d" | "90d";

type AnalyticsData = {
  range_days: number;
  kpis: {
    total_conversations: number;
    bot_resolved_rate: number;
    escalated_conversations: number;
    open_tickets: number;
    open_gaps: number;
    avg_confidence: number | null;
  };
  conversations_per_day: { date: string; count: number }[];
  top_gaps: { id: number; question: string; count: number }[];
};

const tooltipStyle = {
  background: "var(--surface)",
  border: "1px solid var(--line)",
  borderRadius: "8px",
  boxShadow: "var(--shadow-2)",
  fontSize: "12px",
  color: "var(--ink)",
};

export default function AnalyticsPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const businessId = useBusinessId();
  const [range, setRange] = useState<RangeKey>("7d");

  const analyticsQuery = useQuery({
    queryKey: ["analytics", businessId, range],
    queryFn: () =>
      apiFetch<AnalyticsData>(`/api/v1/dashboard/analytics/overview/?range=${range}`, {
        businessId,
      }),
    enabled: Boolean(businessId),
  });

  const data = analyticsQuery.data;
  const resolutionPercent = data ? Math.round(data.kpis.bot_resolved_rate * 100) : 0;

  return (
    <section className="mx-auto max-w-6xl space-y-6">
      <PageHeader
        meta={
          <>
            <span className="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden="true" />
            <span className="nums">{data ? `${data.range_days}d` : "—"}</span>
          </>
        }
        title={t("analyticsTitle")}
        actions={
          <SegmentedControl<RangeKey>
            ariaLabel={t("analyticsTitle")}
            value={range}
            onChange={setRange}
            options={[
              { value: "7d", label: t("range7") },
              { value: "30d", label: t("range30") },
              { value: "90d", label: t("range90") },
            ]}
          />
        }
      />

      {analyticsQuery.isLoading ? (
        <div className="space-y-4">
          <div className="grid gap-px overflow-hidden rounded-card border border-line bg-line md:grid-cols-4">
            <Skeleton className="h-64 md:col-span-2 md:row-span-2 rounded-none" />
            <Skeleton className="h-32 rounded-none" />
            <Skeleton className="h-32 rounded-none" />
            <Skeleton className="h-32 rounded-none" />
            <Skeleton className="h-32 rounded-none" />
          </div>
          <Skeleton className="h-72 w-full" />
        </div>
      ) : analyticsQuery.isError || !data ? (
        <Card role="alert" className="text-center">
          <p className="text-sm text-danger">{t("loadFailed")}</p>
          <Button className="mt-3" variant="outline" onClick={() => void analyticsQuery.refetch()}>
            {t("retry")}
          </Button>
        </Card>
      ) : (
        <>
          <div
            className="grid gap-px overflow-hidden rounded-card border border-line bg-line md:grid-cols-4"
            aria-label={t("analyticsTitle")}
            role="group"
          >
            <div
              data-testid="kpi-bot-resolution"
              className="relative flex flex-col justify-between overflow-hidden bg-surface p-6 md:col-span-2 md:row-span-2"
            >
              <div className="flex items-center justify-between gap-3">
                <span className="text-sm font-medium text-ink-muted">{t("botResolutionRate")}</span>
                <span className="flex h-9 w-9 items-center justify-center rounded-control bg-primary-soft text-primary">
                  <BarChart3 aria-hidden="true" className="h-[18px] w-[18px]" strokeWidth={1.75} />
                </span>
              </div>
              <div className="mt-6">
                <p className="nums font-display text-4xl font-bold leading-none tracking-[-0.04em] text-ink lg:text-6xl">
                  {resolutionPercent}%
                </p>
                <div className="mt-5 flex items-center gap-3">
                  <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-sunken">
                    <div
                      className="h-full origin-left rounded-full bg-primary"
                      style={{ transform: `scaleX(${Math.min(1, Math.max(0, data.kpis.bot_resolved_rate))})` }}
                    />
                  </div>
                  <span className="nums font-mono text-[11px] text-ink-muted">
                    {t("totalConversations")}: {data.kpis.total_conversations}
                  </span>
                </div>
              </div>
              <div className="mt-6 flex items-baseline justify-between gap-3 border-t border-line pt-3">
                <span className="text-xs font-medium text-ink-muted">{t("avgConfidence")}</span>
                <span className="nums font-display text-lg font-bold leading-none text-ink">
                  {data.kpis.avg_confidence === null
                    ? "—"
                    : `${Math.round(data.kpis.avg_confidence * 100)}%`}
                </span>
              </div>
            </div>

            <div className="bg-surface p-4">
              <span className="text-xs font-medium text-ink-muted">{t("totalConversations")}</span>
              <p className="nums mt-2 font-display text-3xl font-bold leading-none text-ink">
                {data.kpis.total_conversations}
              </p>
            </div>
            <div className="bg-surface p-4">
              <span className="text-xs font-medium text-ink-muted">{t("escalated")}</span>
              <p className="nums mt-2 font-display text-3xl font-bold leading-none text-ink">
                {data.kpis.escalated_conversations}
              </p>
            </div>
            <div className="bg-surface p-4">
              <span className="text-xs font-medium text-ink-muted">{t("openTickets")}</span>
              <p className="nums mt-2 font-display text-3xl font-bold leading-none text-ink">
                {data.kpis.open_tickets}
              </p>
            </div>
            <div className="bg-surface p-4">
              <span className="text-xs font-medium text-ink-muted">{t("openGaps")}</span>
              <p className="nums mt-2 font-display text-3xl font-bold leading-none text-ink">
                {data.kpis.open_gaps}
              </p>
            </div>
          </div>

          {data.kpis.total_conversations === 0 ? (
            <EmptyState
              icon={<BarChart3 aria-hidden="true" className="h-7 w-7" strokeWidth={1.75} />}
              title={t("noConversations")}
              description={t("noConversationsBody")}
              action={
                <Button onClick={() => navigate("/knowledge?tab=test")}>
                  <MessageSquarePlus aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
                  {t("askTestQuestion")}
                </Button>
              }
            />
          ) : (
            <div className="overflow-hidden rounded-card border border-line bg-surface">
              <div className="grid lg:grid-cols-[1.15fr_0.85fr] lg:divide-x lg:divide-line">
                <div className="p-5">
                  <div className="mb-4 flex items-center justify-between gap-2">
                    <h2 className="font-display text-base font-semibold text-ink">{t("conversationsPerDay")}</h2>
                    <span className="font-mono text-[10px] text-ink-muted">{t("rangeLabel")}</span>
                  </div>
                  <div role="img" aria-label={t("conversationsPerDay")} className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={data.conversations_per_day} margin={{ top: 8, right: 12, bottom: 4, left: -18 }}>
                        <CartesianGrid stroke="var(--line)" vertical={false} strokeDasharray="2 4" />
                        <XAxis
                          dataKey="date"
                          tick={{ fill: "var(--ink-muted)", fontSize: 11 }}
                          tickLine={false}
                          axisLine={{ stroke: "var(--line-strong)" }}
                          tickFormatter={(value: string) => value.slice(5)}
                        />
                        <YAxis
                          allowDecimals={false}
                          tick={{ fill: "var(--ink-muted)", fontSize: 11 }}
                          tickLine={false}
                          axisLine={false}
                        />
                        <Tooltip contentStyle={tooltipStyle} cursor={{ stroke: "var(--line-strong)" }} />
                        <Line
                          type="monotone"
                          dataKey="count"
                          name={t("conversationsPerDay")}
                          stroke="var(--primary)"
                          strokeWidth={2.5}
                          dot={false}
                          activeDot={{ r: 4 }}
                        />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                  <table className="sr-only" aria-label={t("conversationsPerDay")}>
                    <thead>
                      <tr>
                        <th>Date</th>
                        <th>Count</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.conversations_per_day.map((point) => (
                        <tr key={point.date}>
                          <td>{point.date}</td>
                          <td>{point.count}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div className="border-t border-line p-5 lg:border-t-0">
                  <div className="mb-4 flex items-center justify-between gap-2">
                    <h2 className="font-display text-base font-semibold text-ink">{t("topGaps")}</h2>
                    <span className="font-mono text-[10px] text-ink-muted">TOP 5</span>
                  </div>
                  {data.top_gaps.length === 0 ? (
                    <p className="text-sm text-ink-muted">{t("noOpenGaps")}</p>
                  ) : (
                    <>
                      <div role="img" aria-label={t("topGaps")} className="h-64">
                        <ResponsiveContainer width="100%" height="100%">
                          <BarChart
                            data={data.top_gaps}
                            layout="vertical"
                            margin={{ top: 4, right: 16, bottom: 4, left: 4 }}
                          >
                            <CartesianGrid stroke="var(--line)" horizontal={false} strokeDasharray="2 4" />
                            <XAxis
                              type="number"
                              allowDecimals={false}
                              tick={{ fill: "var(--ink-muted)", fontSize: 11 }}
                              tickLine={false}
                              axisLine={{ stroke: "var(--line-strong)" }}
                            />
                            <YAxis
                              type="category"
                              dataKey="question"
                              width={150}
                              tick={{ fill: "var(--ink-muted)", fontSize: 11 }}
                              tickLine={false}
                              axisLine={false}
                              tickFormatter={(value: string) =>
                                value.length > 24 ? `${value.slice(0, 24)}…` : value
                              }
                            />
                            <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "var(--sunken)" }} />
                            <Bar dataKey="count" name={t("topGaps")} fill="var(--primary)" radius={[0, 3, 3, 0]} barSize={16} />
                          </BarChart>
                        </ResponsiveContainer>
                      </div>
                      <table className="sr-only" aria-label={t("topGaps")}>
                        <thead>
                          <tr>
                            <th>Question</th>
                            <th>Count</th>
                          </tr>
                        </thead>
                        <tbody>
                          {data.top_gaps.map((gap) => (
                            <tr key={gap.id}>
                              <td>{gap.question}</td>
                              <td>{gap.count}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </>
                  )}
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </section>
  );
}
