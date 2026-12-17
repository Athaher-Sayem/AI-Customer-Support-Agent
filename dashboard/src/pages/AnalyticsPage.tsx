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
import { Button, Card, EmptyState, SegmentedControl, Skeleton } from "@asc/design";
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

  return (
    <section className="mx-auto max-w-6xl space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-ink">{t("analyticsTitle")}</h1>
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
      </div>

      {analyticsQuery.isLoading ? (
        <div className="space-y-4">
          <div className="grid gap-4 md:grid-cols-4">
            <Skeleton className="h-28 md:col-span-2 md:row-span-2" />
            <Skeleton className="h-24" />
            <Skeleton className="h-24" />
          </div>
          <Skeleton className="h-64 w-full" />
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
            className="grid grid-cols-1 gap-4 md:grid-cols-3 lg:grid-cols-4"
            aria-label={t("analyticsTitle")}
            role="group"
          >
            <Card
              className="flex flex-col justify-between border-primary md:col-span-2 md:row-span-2"
              data-testid="kpi-bot-resolution"
            >
              <div className="flex items-center justify-between">
                <span className="text-sm font-medium text-ink-muted">{t("botResolutionRate")}</span>
                <BarChart3 aria-hidden="true" className="h-5 w-5 text-primary" strokeWidth={1.75} />
              </div>
              <p className="nums mt-4 text-4xl font-semibold text-ink">
                {Math.round(data.kpis.bot_resolved_rate * 100)}%
              </p>
              <p className="mt-2 text-sm text-ink-muted">
                {t("totalConversations")}: <span className="nums">{data.kpis.total_conversations}</span>
              </p>
            </Card>
            <Card>
              <span className="text-sm font-medium text-ink-muted">{t("totalConversations")}</span>
              <p className="nums mt-2 text-2xl font-semibold text-ink">{data.kpis.total_conversations}</p>
            </Card>
            <Card>
              <span className="text-sm font-medium text-ink-muted">{t("escalated")}</span>
              <p className="nums mt-2 text-2xl font-semibold text-ink">
                {data.kpis.escalated_conversations}
              </p>
            </Card>
            <Card>
              <span className="text-sm font-medium text-ink-muted">{t("openTickets")}</span>
              <p className="nums mt-2 text-2xl font-semibold text-ink">{data.kpis.open_tickets}</p>
            </Card>
            <Card>
              <span className="text-sm font-medium text-ink-muted">{t("openGaps")}</span>
              <p className="nums mt-2 text-2xl font-semibold text-ink">{data.kpis.open_gaps}</p>
            </Card>
            <Card>
              <span className="text-sm font-medium text-ink-muted">{t("avgConfidence")}</span>
              <p className="nums mt-2 text-2xl font-semibold text-ink">
                {data.kpis.avg_confidence === null
                  ? "—"
                  : `${Math.round(data.kpis.avg_confidence * 100)}%`}
              </p>
            </Card>
          </div>

          {data.kpis.total_conversations === 0 ? (
            <EmptyState
              icon={<BarChart3 aria-hidden="true" className="h-8 w-8" strokeWidth={1.75} />}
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
            <div className="grid gap-4 lg:grid-cols-2">
              <Card>
                <h2 className="mb-3 text-md font-semibold text-ink">{t("conversationsPerDay")}</h2>
                <div role="img" aria-label={t("conversationsPerDay")} className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={data.conversations_per_day} margin={{ top: 8, right: 16, bottom: 8, left: 0 }}>
                      <CartesianGrid stroke="var(--line)" strokeDasharray="3 3" />
                      <XAxis
                        dataKey="date"
                        tick={{ fill: "var(--ink-muted)", fontSize: 12 }}
                        tickFormatter={(value: string) => value.slice(5)}
                      />
                      <YAxis allowDecimals={false} tick={{ fill: "var(--ink-muted)", fontSize: 12 }} />
                      <Tooltip />
                      <Line
                        type="monotone"
                        dataKey="count"
                        name={t("conversationsPerDay")}
                        stroke="var(--primary)"
                        strokeWidth={2}
                        dot={{ r: 3 }}
                        activeDot={{ r: 5 }}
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
              </Card>

              <Card>
                <h2 className="mb-3 text-md font-semibold text-ink">{t("topGaps")}</h2>
                {data.top_gaps.length === 0 ? (
                  <p className="text-sm text-ink-muted">{t("noOpenGaps")}</p>
                ) : (
                  <>
                    <div role="img" aria-label={t("topGaps")} className="h-64">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart
                          data={data.top_gaps}
                          layout="vertical"
                          margin={{ top: 8, right: 24, bottom: 8, left: 8 }}
                        >
                          <CartesianGrid stroke="var(--line)" strokeDasharray="3 3" />
                          <XAxis type="number" allowDecimals={false} tick={{ fill: "var(--ink-muted)", fontSize: 12 }} />
                          <YAxis
                            type="category"
                            dataKey="question"
                            width={140}
                            tick={{ fill: "var(--ink-muted)", fontSize: 12 }}
                            tickFormatter={(value: string) =>
                              value.length > 22 ? `${value.slice(0, 22)}…` : value
                            }
                          />
                          <Tooltip />
                          <Bar dataKey="count" name={t("topGaps")} fill="var(--primary)" radius={[0, 4, 4, 0]} />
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
              </Card>
            </div>
          )}

        </>
      )}
    </section>
  );
}
