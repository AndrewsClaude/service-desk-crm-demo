import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import { getClient } from "../../api/clients";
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
import { StatusBadge } from "../orders/components/StatusBadge";
import { DeviceForm } from "../devices/DeviceForm";
import { ClientForm } from "./ClientForm";

export function ClientCardPage() {
  const { id } = useParams();
  const clientId = Number(id);
  const [clientFormOpen, setClientFormOpen] = useState(false);
  const [deviceFormOpen, setDeviceFormOpen] = useState(false);

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: queryKeys.client(clientId),
    queryFn: () => getClient(clientId),
    enabled: Number.isFinite(clientId),
  });

  if (isLoading) {
    return <Spinner />;
  }

  if (isError || !data) {
    return (
      <ErrorState
        message={error instanceof Error ? error.message : "Клиент не найден"}
        onRetry={() => void refetch()}
      />
    );
  }

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={data.full_name}
        description={`Клиент с ${formatDate(data.created_at)} · ${data.orders_count} заявок`}
        actions={
          <div className="flex gap-2">
            <Button variant="secondary" onClick={() => setClientFormOpen(true)}>
              Редактировать
            </Button>
            <Button onClick={() => setDeviceFormOpen(true)}>
              Добавить устройство
            </Button>
          </div>
        }
      />

      <Card title="Контакты">
        <dl className="grid gap-3 text-sm sm:grid-cols-2">
          <div>
            <dt className="text-[var(--color-muted)]">Телефон</dt>
            <dd className="mt-0.5 font-medium">{data.phone}</dd>
          </div>
          <div>
            <dt className="text-[var(--color-muted)]">E-mail</dt>
            <dd className="mt-0.5 font-medium">{data.email ?? "—"}</dd>
          </div>
          <div className="sm:col-span-2">
            <dt className="text-[var(--color-muted)]">Заметка</dt>
            <dd className="mt-0.5 whitespace-pre-wrap">{data.note ?? "—"}</dd>
          </div>
        </dl>
      </Card>

      <Card title="Устройства" description="Техника, принятая от клиента.">
        {data.devices.length === 0 ? (
          <EmptyState
            title="Устройств пока нет"
            description="Добавьте устройство, чтобы создать заявку."
            action={
              <Button onClick={() => setDeviceFormOpen(true)}>
                Добавить устройство
              </Button>
            }
          />
        ) : (
          <ul className="flex flex-col divide-y divide-[var(--color-border)]">
            {data.devices.map((device) => (
              <li key={device.id} className="flex flex-wrap justify-between gap-2 py-3">
                <div>
                  <Link
                    to={`/devices/${device.id}`}
                    className="font-medium text-[var(--color-primary)] hover:underline"
                  >
                    {device.brand} {device.model}
                  </Link>
                  <p className="text-[13px] text-[var(--color-muted)]">
                    Серийный номер: {device.serial_number ?? "—"}
                  </p>
                </div>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card title="История заявок">
        {data.orders.length === 0 ? (
          <EmptyState
            title="Заявок пока нет"
            description="Создайте заявку из раздела «Заявки»."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="table-cards table-history w-full min-w-[520px] text-left text-sm">
              <thead className="border-b border-[var(--color-border)] text-[13px] text-[var(--color-muted)]">
                <tr>
                  <th className="py-2 pr-4 font-medium">Номер</th>
                  <th className="py-2 pr-4 font-medium">Дата</th>
                  <th className="py-2 font-medium">Статус</th>
                </tr>
              </thead>
              <tbody>
                {data.orders.map((order) => (
                  <tr
                    key={order.id}
                    className="border-b border-[var(--color-border)] last:border-0"
                  >
                    <td className="py-3 pr-4">
                      <Link
                        to={`/orders/${order.id}`}
                        className="font-medium text-[var(--color-primary)] hover:underline"
                      >
                        {order.number}
                      </Link>
                    </td>
                    <td className="py-3 pr-4 text-[var(--color-muted)]">
                      {formatDate(order.created_at)}
                    </td>
                    <td className="py-3">
                      <StatusBadge status={order.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <ClientForm
        open={clientFormOpen}
        client={data}
        onClose={() => setClientFormOpen(false)}
      />
      <DeviceForm
        open={deviceFormOpen}
        clientId={clientId}
        onClose={() => setDeviceFormOpen(false)}
      />
    </div>
  );
}
