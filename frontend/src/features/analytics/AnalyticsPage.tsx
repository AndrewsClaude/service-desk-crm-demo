import { useMemo } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { Card, EmptyState, ErrorState, Select, Spinner } from "../../components/ui";
import { PageHeader } from "../../components/layout/PageHeader";
import { formatDate, formatMoney } from "../../lib/format";
import { ORDER_STATUS_LABELS } from "../../lib/statusLabels";
import type { OrderStatus } from "../../api/types";
import { useMe } from "../auth/useMe";
import {
  useAnalyticsSummary,
  useMasterLoad,
  useRevenue,
  type AnalyticsPeriod,
} from "../../api/analytics";
import { OrderList } from "../overview/OverviewPage";

const PERIODS = ["7", "30", "90", "all"];
const STATUSES: OrderStatus[] = [
  "new",
  "accepted",
  "diagnostics",
  "estimate_pending",
  "waiting_parts",
  "in_repair",
  "ready",
  "issued",
  "cancelled",
];

function periodFromValue(value: string): AnalyticsPeriod {
  if (value === "all") return { dateFrom: "2000-01-01" };
  const days = Number(value) || 30;
  const end = new Date();
  const start = new Date();
  start.setDate(start.getDate() - days + 1);
  return {
    dateFrom: start.toISOString().slice(0, 10),
    dateTo: end.toISOString().slice(0, 10),
  };
}

function message(error: unknown): string {
  return error instanceof Error ? error.message : "Ошибка загрузки";
}

export function AnalyticsPage() {
  const [params, setParams] = useSearchParams();
  const rawPeriod = params.get("period") ?? "30";
  const periodValue = PERIODS.includes(rawPeriod) ? rawPeriod : "30";
  const period = useMemo(() => periodFromValue(periodValue), [periodValue]);
  const { data: user } = useMe();
  const summary = useAnalyticsSummary(period);
  const load = useMasterLoad(period);
  const revenue = useRevenue(period, Boolean(user) && user?.role !== "master");
  const maxStatus = summary.data
    ? Math.max(1, ...Object.values(summary.data.orders_by_status))
    : 1;

  return (
    <div>
      <PageHeader
        title="Аналитика"
        description={
          user?.role === "master"
            ? "Ваши заявки и загрузка за выбранный период."
            : "Показатели сервиса за выбранный период."
        }
        actions={
          <Select
            label="Период"
            value={periodValue}
            onChange={(event) => {
              const next = new URLSearchParams(params);
              next.set("period", event.target.value);
              setParams(next, { replace: true });
            }}
          >
            <option value="7">7 дней</option>
            <option value="30">30 дней</option>
            <option value="90">90 дней</option>
            <option value="all">Всё время</option>
          </Select>
        }
      />

      {summary.isLoading ? (
        <Spinner />
      ) : summary.isError ? (
        <ErrorState
          message={message(summary.error)}
          onRetry={() => void summary.refetch()}
        />
      ) : summary.data ? (
        <div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-3">
            <Metric label="Создано заявок" value={summary.data.created_count} />
            <Metric label="Завершено заявок" value={summary.data.completed_count} />
            <Metric
              label="Требуют внимания"
              value={summary.data.attention_orders.length}
            />
          </div>

          <Card
            title="Заявки по статусам"
            description={`${formatDate(summary.data.date_from)} — ${formatDate(summary.data.date_to)}`}
          >
            <div className="space-y-2">
              {STATUSES.map((status) => {
                const count = summary.data.orders_by_status[status] ?? 0;
                return (
                  <Link
                    key={status}
                    to={`/orders?status=${status}`}
                    className="flex items-center gap-3 rounded-[var(--radius-sm)] text-sm hover:bg-[var(--color-surface-muted)]"
                  >
                    <span className="w-44 shrink-0 px-1 text-[var(--color-muted)]">
                      {ORDER_STATUS_LABELS[status]}
                    </span>
                    <div className="h-2.5 flex-1 overflow-hidden rounded-full bg-[var(--color-surface-muted)]">
                      <div
                        className="h-full rounded-full bg-[var(--color-primary)]"
                        style={{ width: `${(count / maxStatus) * 100}%` }}
                      />
                    </div>
                    <span className="w-8 px-1 text-right font-medium">{count}</span>
                  </Link>
                );
              })}
            </div>
          </Card>

          <Card title="Загрузка мастеров">
            {load.isLoading ? (
              <Spinner />
            ) : load.isError ? (
              <ErrorState
                message={message(load.error)}
                onRetry={() => void load.refetch()}
              />
            ) : !load.data?.length ? (
              <EmptyState title="Нет активных мастеров" />
            ) : (
              <div className="overflow-x-auto">
                <table className="table-cards table-load w-full min-w-[560px] text-left text-sm">
                  <thead className="text-[12px] uppercase tracking-wide text-[var(--color-muted)]">
                    <tr>
                      <th className="px-2 py-2">Мастер</th>
                      <th className="px-2 py-2">Активные заявки</th>
                      <th className="px-2 py-2">Работы</th>
                      <th className="px-2 py-2">Доля</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--color-border)]">
                    {load.data.map((row) => (
                      <tr key={row.master_id}>
                        <td className="px-2 py-2 font-medium">{row.name}</td>
                        <td className="px-2 py-2">{row.active_orders}</td>
                        <td className="px-2 py-2">{row.works_count}</td>
                        <td className="px-2 py-2">
                          {(Number(row.share) * 100).toFixed(1)}%
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>

          {user?.role !== "master" ? (
            <Card title="Оплаты и возвраты за период">
              {revenue.isLoading ? (
                <Spinner />
              ) : revenue.isError ? (
                <ErrorState
                  message={message(revenue.error)}
                  onRetry={() => void revenue.refetch()}
                />
              ) : revenue.data ? (
                <table className="w-full text-left text-sm">
                  <tbody className="divide-y divide-[var(--color-border)]">
                    <tr>
                      <th className="py-2 font-medium">Поступления</th>
                      <td className="py-2 text-right">
                        {formatMoney(revenue.data.payments_total)}
                      </td>
                    </tr>
                    <tr>
                      <th className="py-2 font-medium">Возвраты</th>
                      <td className="py-2 text-right text-[var(--color-danger)]">
                        − {formatMoney(revenue.data.refunds_total)}
                      </td>
                    </tr>
                    <tr>
                      <th className="py-2 font-semibold">Выручка</th>
                      <td className="py-2 text-right font-semibold">
                        {formatMoney(revenue.data.revenue)}
                      </td>
                    </tr>
                  </tbody>
                </table>
              ) : null}
            </Card>
          ) : null}

          <div className="grid gap-4 xl:grid-cols-2">
            <Card title="Требуют внимания">
              {summary.data.attention_orders.length === 0 ? (
                <EmptyState title="Нет заявок без внимания" />
              ) : (
                <OrderList rows={summary.data.attention_orders} />
              )}
            </Card>
            <Card title="Последние заявки">
              {summary.data.recent_orders.length === 0 ? (
                <EmptyState title="Заявок пока нет" />
              ) : (
                <OrderList rows={summary.data.recent_orders} />
              )}
            </Card>
          </div>
        </div>
      ) : null}
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-4">
      <div className="text-[12px] uppercase tracking-wide text-[var(--color-muted)]">
        {label}
      </div>
      <div className="mt-1 text-2xl font-semibold text-[var(--color-text)]">
        {value}
      </div>
    </div>
  );
}
