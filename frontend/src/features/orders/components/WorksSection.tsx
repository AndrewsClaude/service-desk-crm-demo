import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { getWorks } from "../../../api/orders";
import type { OrderCard, UserOption, Work } from "../../../api/types";
import {
  Button,
  EmptyState,
  ErrorState,
  Spinner,
} from "../../../components/ui";
import { formatDate, formatMoney } from "../../../lib/format";
import { queryKeys } from "../../../lib/queryKeys";
import { useMe } from "../../auth/useMe";
import { WorkForm } from "./WorkForm";

const CLOSED = new Set(["ready", "issued", "cancelled"]);

interface WorksSectionProps {
  order: OrderCard;
  masters: UserOption[];
}

export function WorksSection({ order, masters }: WorksSectionProps) {
  const { data: user } = useMe();
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<Work | null>(null);
  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: queryKeys.works(order.id),
    queryFn: () => getWorks(order.id),
  });

  const isMaster = user?.role === "master";
  const closed = CLOSED.has(order.status);
  const canAdd = !closed && Boolean(user);
  const canEdit = (work: Work) =>
    !closed && (isMaster ? work.executor.id === user?.id : true);

  const items = data?.items ?? [];
  const total = items.reduce((sum, item) => sum + Number(item.cost), 0);

  return (
    <div className="flex flex-col gap-4">
      {isLoading ? (
        <Spinner />
      ) : isError || !data ? (
        <ErrorState
          message={error instanceof Error ? error.message : "Ошибка загрузки"}
          onRetry={() => void refetch()}
        />
      ) : items.length === 0 ? (
        <EmptyState
          title="Работы ещё не добавлены"
          description="Мастер фиксирует выполненные работы и их стоимость."
          action={
            canAdd ? (
              <Button onClick={() => setFormOpen(true)}>Добавить работу</Button>
            ) : undefined
          }
        />
      ) : (
        <>
          <div className="overflow-x-auto">
            <table className="table-cards table-works w-full min-w-[640px] text-left text-sm">
              <thead className="border-b border-[var(--color-border)] text-[13px] text-[var(--color-muted)]">
                <tr>
                  <th className="py-2 pr-4 font-medium">Название</th>
                  <th className="py-2 pr-4 font-medium">Исполнитель</th>
                  <th className="py-2 pr-4 font-medium">Дата</th>
                  <th className="py-2 pr-4 font-medium">Стоимость</th>
                  <th className="py-2 font-medium" />
                </tr>
              </thead>
              <tbody>
                {items.map((work) => (
                  <tr
                    key={work.id}
                    className="border-b border-[var(--color-border)] last:border-0"
                  >
                    <td className="py-3 pr-4">{work.title}</td>
                    <td className="py-3 pr-4">{work.executor.full_name}</td>
                    <td className="py-3 pr-4 text-[var(--color-muted)]">
                      {formatDate(work.performed_at)}
                    </td>
                    <td className="py-3 pr-4">{formatMoney(work.cost)}</td>
                    <td className="py-3 text-right">
                      {canEdit(work) ? (
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => {
                            setEditing(work);
                            setFormOpen(true);
                          }}
                        >
                          Изменить
                        </Button>
                      ) : null}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="text-sm font-medium">Сумма работ: {formatMoney(total)}</p>
        </>
      )}

      {canAdd && !formOpen && items.length > 0 ? (
        <div>
          <Button variant="secondary" size="sm" onClick={() => setFormOpen(true)}>
            Добавить работу
          </Button>
        </div>
      ) : null}

      {canAdd && formOpen ? (
        <WorkForm
          orderId={order.id}
          masters={masters}
          work={editing}
          isMaster={isMaster}
          onDone={() => {
            setFormOpen(false);
            setEditing(null);
          }}
        />
      ) : null}
    </div>
  );
}
