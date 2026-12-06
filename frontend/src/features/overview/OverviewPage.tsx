import { useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { Badge, Card, EmptyState, ErrorState, Select, Spinner } from "../../components/ui";
import { PageHeader } from "../../components/layout/PageHeader";
import { formatDate, formatMoney } from "../../lib/format";
import { ORDER_STATUS_LABELS } from "../../lib/statusLabels";
import type { AnalyticsOrderRow, OrderStatus } from "../../api/types";
import { useMe } from "../auth/useMe";
import {
  useAnalyticsSummary,
  useMasterLoad,
  type AnalyticsPeriod,
} from "../../api/analytics";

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

function periodFromDays(value: string): AnalyticsPeriod {
  if (value === "all") return { dateFrom: "2000-01-01" };
  const days = Number(value);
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

export function OverviewPage() {
  const [range, setRange] = useState("30");
  const period = useMemo(() => periodFromDays(range), [range]);
  const { data: user } = useMe();
  const summary = useAnalyticsSummary(period);
  const load = useMasterLoad(period);

  const data = summary.data;
  const maxStatus = data
    ? Math.max(1, ...Object.values(data.orders_by_status))
    : 1;

  return (
    <div>
      <PageHeader
        title="Обзор"
        description={
          user?.role === "master"
            ? "Ваши заявки и загрузка за выбранный период."
            : "Показатели сервиса за выбранный период."
        }
        actions={
          <Select
            label="Период"
            value={range}
            onChange={(event) => setRange(event.target.value)}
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
        <ErrorState message={message(summary.error)} onRetry={() => void summary.refetch()} />
      ) : data ? (
        <div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <Metric label="Создано заявок" value={data.created_count} />
            <Metric label="Завершено заявок" value={data.completed_count} />
            {data.revenue !== undefined ? (
              <Metric label="Выручка за период" value={formatMoney(data.revenue)} />
            ) : null}
            <Metric label="Требуют внимания" value={data.attention_orders.length} />
          </div>

          <Card title="Заявки по статусам">
            {data.created_count === 0 ? (
              <EmptyState
                title="За период заявок нет"
                description="Измените период или создайте заявку."
              />
            ) : (
              <div className="space-y-2">
                {STATUSES.map((status) => {
                  const count = data.orders_by_status[status] ?? 0;
                  return (
                    <div key={status} className="flex items-center gap-3 text-sm">
                      <span className="w-44 shrink-0 text-[var(--color-muted)]">
                        {ORDER_STATUS_LABELS[status]}
                      </span>
                      <div className="h-2.5 flex-1 overflow-hidden rounded-full bg-[var(--color-surface-muted)]">
                        <div
                          className="h-full rounded-full bg-[var(--color-primary)]"
                          style={{ width: `${(count / maxStatus) * 100}%` }}
                        />
                      </div>
                      <span className="w-8 text-right font-medium">{count}</span>
                    </div>
                  );
                })}
              </div>
            )}
          </Card>

          <div className="grid gap-4 xl:grid-cols-2">
            <Card title="Требуют внимания">
              {data.attention_orders.length === 0 ? (
                <EmptyState
                  title="Нет заявок без внимания"
                  description="Все заявки в норме."
                />
              ) : (
                <OrderList rows={data.attention_orders} />
              )}
            </Card>
            <Card title="Последние заявки">
              {data.recent_orders.length === 0 ? (
                <EmptyState title="Заявок пока нет" />
              ) : (
                <OrderList rows={data.recent_orders} />
              )}
            </Card>
          </div>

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
              <ul className="divide-y divide-[var(--color-border)]">
                {load.data.map((row) => (
                  <li
                    key={row.master_id}
                    className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm"
                  >
                    <span className="font-medium">{row.name}</span>
                    <span className="text-[var(--color-muted)]">
                      активных: {row.active_orders} · работ: {row.works_count} · доля:{" "}
                      {(Number(row.share) * 100).toFixed(1)}%
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </Card>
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

export function OrderList({ rows }: { rows: AnalyticsOrderRow[] }) {
  return (
    <ul className="divide-y divide-[var(--color-border)]">
      {rows.map((row) => (
        <li
          key={row.id}
          className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm"
        >
          <Link
            className="font-medium text-[var(--color-primary)] hover:underline"
            to={`/orders/${row.id}`}
          >
            {row.number}
          </Link>
          <span className="text-[var(--color-muted)]">
            {row.client_name} · {row.device_name}
          </span>
          <span className="flex items-center gap-2">
            <Badge tone="info">{ORDER_STATUS_LABELS[row.status]}</Badge>
            <span className="text-[12px] text-[var(--color-muted)]">
              {formatDate(row.created_at)}
            </span>
          </span>
        </li>
      ))}
    </ul>
  );
}
