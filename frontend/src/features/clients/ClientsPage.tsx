import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { listClients } from "../../api/clients";
import { PageHeader } from "../../components/layout/PageHeader";
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  Spinner,
} from "../../components/ui";
import { formatDate } from "../../lib/format";
import { queryKeys } from "../../lib/queryKeys";
import { useDebouncedValue } from "../../lib/useDebouncedValue";
import { ClientForm } from "./ClientForm";

const PAGE_SIZE = 20;

export function ClientsPage() {
  const [search, setSearch] = useState("");
  const debounced = useDebouncedValue(search);
  const [page, setPage] = useState(1);
  const [formOpen, setFormOpen] = useState(false);

  useEffect(() => {
    setPage(1);
  }, [debounced]);

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: [...queryKeys.clients, debounced, page],
    queryFn: () => listClients({ search: debounced, page, pageSize: PAGE_SIZE }),
  });

  const pages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1;

  return (
    <div>
      <PageHeader
        title="Клиенты"
        description="Контакты, устройства и история обращений."
        actions={
          <Button onClick={() => setFormOpen(true)}>Создать клиента</Button>
        }
      />

      <Card
        actions={
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Поиск по имени или телефону"
            aria-label="Поиск клиентов"
            className="h-9 w-full max-w-xs rounded-[var(--radius-md)] border border-[var(--color-border-strong)] bg-[var(--color-surface)] px-3 text-sm outline-none focus:border-[var(--color-primary)] md:w-72"
          />
        }
      >
        {isLoading ? (
          <Spinner />
        ) : isError ? (
          <ErrorState
            message={error instanceof Error ? error.message : "Ошибка загрузки"}
            onRetry={() => void refetch()}
          />
        ) : !data || data.items.length === 0 ? (
          <EmptyState
            title="Клиентов пока нет"
            description="Добавьте первого клиента, чтобы принимать устройства в ремонт."
            action={
              <Button onClick={() => setFormOpen(true)}>Создать клиента</Button>
            }
          />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="table-cards table-clients w-full min-w-[640px] text-left text-sm">
                <thead className="border-b border-[var(--color-border)] text-[13px] text-[var(--color-muted)]">
                  <tr>
                    <th className="py-2 pr-4 font-medium">Имя</th>
                    <th className="py-2 pr-4 font-medium">Телефон</th>
                    <th className="py-2 pr-4 font-medium">E-mail</th>
                    <th className="py-2 pr-4 font-medium">Заявки</th>
                    <th className="py-2 font-medium">Добавлен</th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((client) => (
                    <tr
                      key={client.id}
                      className="border-b border-[var(--color-border)] last:border-0"
                    >
                      <td className="py-3 pr-4">
                        <Link
                          to={`/clients/${client.id}`}
                          className="font-medium text-[var(--color-primary)] hover:underline"
                        >
                          {client.full_name}
                        </Link>
                      </td>
                      <td className="py-3 pr-4 text-[var(--color-text)]">
                        {client.phone}
                      </td>
                      <td className="py-3 pr-4 text-[var(--color-muted)]">
                        {client.email ?? "—"}
                      </td>
                      <td className="py-3 pr-4">{client.orders_count}</td>
                      <td className="py-3 text-[var(--color-muted)]">
                        {formatDate(client.created_at)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="mt-4 flex items-center justify-between gap-3 text-sm text-[var(--color-muted)]">
              <span>
                Всего: {data.total} · Страница {page} из {pages}
              </span>
              <div className="flex gap-2">
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={page <= 1}
                  onClick={() => setPage((value) => value - 1)}
                >
                  Назад
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={page >= pages}
                  onClick={() => setPage((value) => value + 1)}
                >
                  Вперёд
                </Button>
              </div>
            </div>
          </>
        )}
      </Card>

      <ClientForm open={formOpen} onClose={() => setFormOpen(false)} />
    </div>
  );
}
