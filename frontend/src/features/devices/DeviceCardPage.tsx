import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import { getDevice } from "../../api/devices";
import { DEVICE_TYPE_LABELS } from "../../api/types";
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
import { DeviceForm } from "./DeviceForm";

export function DeviceCardPage() {
  const { id } = useParams();
  const deviceId = Number(id);
  const [formOpen, setFormOpen] = useState(false);

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: queryKeys.device(deviceId),
    queryFn: () => getDevice(deviceId),
    enabled: Number.isFinite(deviceId),
  });

  if (isLoading) {
    return <Spinner />;
  }

  if (isError || !data) {
    return (
      <ErrorState
        message={error instanceof Error ? error.message : "Устройство не найдено"}
        onRetry={() => void refetch()}
      />
    );
  }

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={`${data.brand} ${data.model}`}
        description="Карточка устройства."
        actions={
          <Button variant="secondary" onClick={() => setFormOpen(true)}>
            Изменить
          </Button>
        }
      />

      <Card title="Характеристики">
        <dl className="grid gap-3 text-sm sm:grid-cols-2">
          <div>
            <dt className="text-[var(--color-muted)]">Тип</dt>
            <dd className="mt-0.5 font-medium">
              {DEVICE_TYPE_LABELS[data.type]}
            </dd>
          </div>
          <div>
            <dt className="text-[var(--color-muted)]">Бренд и модель</dt>
            <dd className="mt-0.5 font-medium">
              {data.brand} {data.model}
            </dd>
          </div>
          <div>
            <dt className="text-[var(--color-muted)]">Серийный номер</dt>
            <dd className="mt-0.5 font-medium">
              {data.serial_number ?? "—"}
            </dd>
          </div>
          <div>
            <dt className="text-[var(--color-muted)]">Добавлено</dt>
            <dd className="mt-0.5 font-medium">{formatDate(data.created_at)}</dd>
          </div>
          <div className="sm:col-span-2">
            <dt className="text-[var(--color-muted)]">Примечания</dt>
            <dd className="mt-0.5 whitespace-pre-wrap">{data.notes ?? "—"}</dd>
          </div>
        </dl>
      </Card>

      <Card title="Владелец">
        <Link
          to={`/clients/${data.client.id}`}
          className="font-medium text-[var(--color-primary)] hover:underline"
        >
          {data.client.full_name}
        </Link>
        <p className="mt-1 text-sm text-[var(--color-muted)]">
          {data.client.phone}
        </p>
      </Card>

      <Card title="История ремонтов">
        {data.orders.length === 0 ? (
          <EmptyState
            title="Ремонтов пока нет"
            description="История появится после создания заявки на это устройство."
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

      <DeviceForm
        open={formOpen}
        clientId={data.client_id}
        device={data}
        onClose={() => setFormOpen(false)}
      />
    </div>
  );
}
