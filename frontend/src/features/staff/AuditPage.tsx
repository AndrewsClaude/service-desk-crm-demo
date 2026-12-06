import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";

import { listAudit } from "../../api/audit";
import { listUsers } from "../../api/users";
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  Input,
  Select,
  Spinner,
} from "../../components/ui";
import { PageHeader } from "../../components/layout/PageHeader";
import { formatDateTime } from "../../lib/format";
import { queryKeys } from "../../lib/queryKeys";

const PAGE_SIZE = 20;
const ENTITY_TYPES = [
  ["", "Все объекты"],
  ["order", "Заявки"],
  ["client", "Клиенты"],
  ["device", "Устройства"],
  ["part", "Запчасти"],
  ["user", "Сотрудники"],
] as const;

export function AuditPage() {
  const [params, setParams] = useSearchParams();
  const entityType = params.get("entity_type") ?? "";
  const entityId = params.get("entity_id") ?? "";
  const actorId = params.get("actor_id") ?? "";
  const dateFrom = params.get("date_from") ?? "";
  const dateTo = params.get("date_to") ?? "";
  const page = Math.max(1, Number(params.get("page") ?? "1") || 1);

  const users = useQuery({
    queryKey: [...queryKeys.users, "audit-options"],
    queryFn: () => listUsers({ pageSize: 100 }),
  });

  const filters = {
    entityType,
    entityId,
    actorId,
    dateFrom,
    dateTo,
    page,
    pageSize: PAGE_SIZE,
  };
  const audit = useQuery({
    queryKey: queryKeys.audit(filters),
    queryFn: () => listAudit(filters),
  });

  const update = (key: string, value: string) => {
    setParams((current) => {
      const next = new URLSearchParams(current);
      if (value) {
        next.set(key, value);
      } else {
        next.delete(key);
      }
      next.delete("page");
      return next;
    });
  };

  const pages = audit.data
    ? Math.max(1, Math.ceil(audit.data.total / PAGE_SIZE))
    : 1;

  return (
    <div>
      <PageHeader
        title="Журнал действий"
        description="История изменений в системе. Пароли и токены в журнал не попадают."
      />

      <Card className="mb-4">
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
          <Select
            label="Тип объекта"
            value={entityType}
            onChange={(event) => update("entity_type", event.target.value)}
          >
            {ENTITY_TYPES.map(([value, label]) => (
              <option key={value || "all"} value={value}>
                {label}
              </option>
            ))}
          </Select>
          <Input
            label="ID объекта"
            inputMode="numeric"
            value={entityId}
            onChange={(event) => update("entity_id", event.target.value)}
          />
          <Select
            label="Пользователь"
            value={actorId}
            onChange={(event) => update("actor_id", event.target.value)}
          >
            <option value="">Все пользователи</option>
            {users.data?.items.map((user) => (
              <option key={user.id} value={user.id}>
                {user.full_name}
              </option>
            ))}
          </Select>
          <Input
            label="С даты"
            type="date"
            value={dateFrom}
            onChange={(event) => update("date_from", event.target.value)}
          />
          <Input
            label="По дату"
            type="date"
            value={dateTo}
            onChange={(event) => update("date_to", event.target.value)}
          />
        </div>
      </Card>

      <Card>
        {audit.isLoading ? (
          <Spinner />
        ) : audit.isError ? (
          <ErrorState
            message={
              audit.error instanceof Error
                ? audit.error.message
                : "Ошибка загрузки журнала"
            }
            onRetry={() => void audit.refetch()}
          />
        ) : !audit.data || audit.data.items.length === 0 ? (
          <EmptyState
            title="Записей нет"
            description="Измените фильтры или выполните действие в системе."
          />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="table-cards table-audit w-full min-w-[760px] text-left text-sm">
                <thead className="text-[12px] uppercase tracking-wide text-[var(--color-muted)]">
                  <tr>
                    <th className="px-2 py-2">Дата</th>
                    <th className="px-2 py-2">Пользователь</th>
                    <th className="px-2 py-2">Действие</th>
                    <th className="px-2 py-2">Объект</th>
                    <th className="px-2 py-2">Описание</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--color-border)]">
                  {audit.data.items.map((item) => (
                    <tr key={item.id}>
                      <td className="px-2 py-2 whitespace-nowrap text-[var(--color-muted)]">
                        {formatDateTime(item.created_at)}
                      </td>
                      <td className="px-2 py-2">{item.actor?.full_name ?? "Система"}</td>
                      <td className="px-2 py-2 font-mono text-[12px]">{item.action}</td>
                      <td className="px-2 py-2 text-[var(--color-muted)]">
                        {item.entity_type}
                        {item.entity_id ? ` #${item.entity_id}` : ""}
                      </td>
                      <td className="px-2 py-2">{item.summary}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="mt-4 flex items-center justify-between gap-3 text-sm text-[var(--color-muted)]">
              <span>
                Всего: {audit.data.total} · Страница {page} из {pages}
              </span>
              <div className="flex gap-2">
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={page <= 1}
                  onClick={() => update("page", String(page - 1))}
                >
                  Назад
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={page >= pages}
                  onClick={() => update("page", String(page + 1))}
                >
                  Вперёд
                </Button>
              </div>
            </div>
          </>
        )}
      </Card>
    </div>
  );
}
