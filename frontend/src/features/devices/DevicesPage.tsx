import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { listClients } from "../../api/clients";
import { listDevices } from "../../api/devices";
import {
  DEVICE_TYPE_LABELS,
  type DeviceType,
} from "../../api/types";
import { PageHeader } from "../../components/layout/PageHeader";
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  Spinner,
} from "../../components/ui";
import { queryKeys } from "../../lib/queryKeys";
import { useDebouncedValue } from "../../lib/useDebouncedValue";

const PAGE_SIZE = 20;
const SELECT_CLASSES =
  "h-9 rounded-[var(--radius-md)] border border-[var(--color-border-strong)] bg-[var(--color-surface)] px-2 text-sm outline-none focus:border-[var(--color-primary)]";

export function DevicesPage() {
  const [type, setType] = useState<DeviceType | "">("");
  const [clientId, setClientId] = useState("");
  const [search, setSearch] = useState("");
  const debounced = useDebouncedValue(search);
  const [page, setPage] = useState(1);

  useEffect(() => {
    setPage(1);
  }, [type, clientId, debounced]);

  const { data: clients } = useQuery({
    queryKey: queryKeys.clients,
    queryFn: () => listClients({ page: 1, pageSize: 100 }),
  });

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: [...queryKeys.devices, type, clientId, debounced, page],
    queryFn: () =>
      listDevices({
        type,
        clientId: clientId ? Number(clientId) : undefined,
        search: debounced,
        page,
        pageSize: PAGE_SIZE,
      }),
  });

  const pages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1;

  return (
    <div>
      <PageHeader
        title="Устройства"
        description="Техника клиентов и история её ремонта."
      />

      <Card>
        <div className="mb-4 flex flex-wrap gap-3">
          <select
            aria-label="Тип устройства"
            value={type}
            onChange={(event) => setType(event.target.value as DeviceType | "")}
            className={SELECT_CLASSES}
          >
            <option value="">Все типы</option>
            {(Object.keys(DEVICE_TYPE_LABELS) as DeviceType[]).map((value) => (
              <option key={value} value={value}>
                {DEVICE_TYPE_LABELS[value]}
              </option>
            ))}
          </select>
          <select
            aria-label="Владелец устройства"
            value={clientId}
            onChange={(event) => setClientId(event.target.value)}
            className={SELECT_CLASSES}
          >
            <option value="">Все владельцы</option>
            {(clients?.items ?? []).map((client) => (
              <option key={client.id} value={String(client.id)}>
                {client.full_name}
              </option>
            ))}
          </select>
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Поиск по серийному номеру"
            aria-label="Поиск устройств"
            className="h-9 w-full max-w-xs rounded-[var(--radius-md)] border border-[var(--color-border-strong)] bg-[var(--color-surface)] px-3 text-sm outline-none focus:border-[var(--color-primary)] md:w-72"
          />
        </div>

        {isLoading ? (
          <Spinner />
        ) : isError ? (
          <ErrorState
            message={error instanceof Error ? error.message : "Ошибка загрузки"}
            onRetry={() => void refetch()}
          />
        ) : !data || data.items.length === 0 ? (
          <EmptyState
            title="Устройств пока нет"
            description="Устройство добавляется из карточки клиента."
          />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="table-cards table-devices w-full min-w-[640px] text-left text-sm">
                <thead className="border-b border-[var(--color-border)] text-[13px] text-[var(--color-muted)]">
                  <tr>
                    <th className="py-2 pr-4 font-medium">Тип</th>
                    <th className="py-2 pr-4 font-medium">Бренд</th>
                    <th className="py-2 pr-4 font-medium">Модель</th>
                    <th className="py-2 pr-4 font-medium">Серийный номер</th>
                    <th className="py-2 font-medium">Клиент</th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((device) => (
                    <tr
                      key={device.id}
                      className="border-b border-[var(--color-border)] last:border-0"
                    >
                      <td className="py-3 pr-4">
                        {DEVICE_TYPE_LABELS[device.type]}
                      </td>
                      <td className="py-3 pr-4">
                        <Link
                          to={`/devices/${device.id}`}
                          className="font-medium text-[var(--color-primary)] hover:underline"
                        >
                          {device.brand}
                        </Link>
                      </td>
                      <td className="py-3 pr-4">{device.model}</td>
                      <td className="py-3 pr-4 text-[var(--color-muted)]">
                        {device.serial_number ?? "—"}
                      </td>
                      <td className="py-3">
                        <Link
                          to={`/clients/${device.client_id}`}
                          className="text-[var(--color-primary)] hover:underline"
                        >
                          {device.client_name ?? `Клиент #${device.client_id}`}
                        </Link>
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
    </div>
  );
}
