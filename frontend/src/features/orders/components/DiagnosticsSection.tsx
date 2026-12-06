import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { getDiagnostics } from "../../../api/orders";
import type { OrderCard } from "../../../api/types";
import {
  Button,
  EmptyState,
  ErrorState,
  Spinner,
} from "../../../components/ui";
import { formatDateTime, formatMoney } from "../../../lib/format";
import { queryKeys } from "../../../lib/queryKeys";
import { useMe } from "../../auth/useMe";
import { DiagnosticForm } from "./DiagnosticForm";

const CLOSED = new Set(["ready", "issued", "cancelled"]);

export function DiagnosticsSection({ order }: { order: OrderCard }) {
  const { data: user } = useMe();
  const [formOpen, setFormOpen] = useState(false);
  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: queryKeys.diagnostics(order.id),
    queryFn: () => getDiagnostics(order.id),
  });

  const canAdd =
    !CLOSED.has(order.status) &&
    (user?.role === "director" || user?.role === "master");

  return (
    <div className="flex flex-col gap-4">
      {isLoading ? (
        <Spinner />
      ) : isError || !data ? (
        <ErrorState
          message={error instanceof Error ? error.message : "Ошибка загрузки"}
          onRetry={() => void refetch()}
        />
      ) : data.items.length === 0 ? (
        <EmptyState
          title="Диагностика ещё не проводилась"
          description="Мастер может зафиксировать результаты осмотра."
          action={
            canAdd ? (
              <Button onClick={() => setFormOpen(true)}>
                Добавить диагностику
              </Button>
            ) : undefined
          }
        />
      ) : (
        <ul className="flex flex-col divide-y divide-[var(--color-border)]">
          {data.items.map((item) => (
            <li key={item.id} className="py-4 first:pt-0 last:pb-0">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <p className="text-sm font-medium">
                  {item.author.full_name}
                </p>
                <p className="text-[13px] text-[var(--color-muted)]">
                  {formatDateTime(item.created_at)}
                </p>
              </div>
              <p className="mt-1 whitespace-pre-wrap text-sm">
                {item.description}
              </p>
              {item.findings ? (
                <p className="mt-1 text-sm text-[var(--color-muted)]">
                  Неисправности: {item.findings}
                </p>
              ) : null}
              {item.proposed_works ? (
                <p className="mt-1 text-sm text-[var(--color-muted)]">
                  Работы: {item.proposed_works}
                </p>
              ) : null}
              {item.needed_parts ? (
                <p className="mt-1 text-sm text-[var(--color-muted)]">
                  Запчасти: {item.needed_parts}
                </p>
              ) : null}
              {item.estimated_cost !== null ? (
                <p className="mt-1 text-sm">
                  Предварительно: {formatMoney(item.estimated_cost)}
                </p>
              ) : null}
            </li>
          ))}
        </ul>
      )}

      {canAdd && !formOpen && (data?.items.length ?? 0) > 0 ? (
        <div>
          <Button variant="secondary" size="sm" onClick={() => setFormOpen(true)}>
            Добавить диагностику
          </Button>
        </div>
      ) : null}

      {canAdd && formOpen ? (
        <DiagnosticForm orderId={order.id} onDone={() => setFormOpen(false)} />
      ) : null}
    </div>
  );
}
