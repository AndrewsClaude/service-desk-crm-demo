import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import { ApiError } from "../../api/client";
import { changeStatus, getOrder, unassignMaster } from "../../api/orders";
import type { OrderStatus } from "../../api/types";
import { listMasters } from "../../api/users";
import { PageHeader } from "../../components/layout/PageHeader";
import {
  Button,
  Card,
  ErrorState,
  Modal,
  Spinner,
  Textarea,
  useToast,
} from "../../components/ui";
import { formatDate, formatDateTime } from "../../lib/format";
import { queryKeys } from "../../lib/queryKeys";
import { ORDER_STATUS_LABELS } from "../../lib/statusLabels";
import { useMe } from "../auth/useMe";
import { AssignMasterModal } from "./components/AssignMasterModal";
import { FinanceSection } from "./components/FinanceSection";
import { AttachmentsSection } from "./components/AttachmentsSection";
import { DiagnosticsSection } from "./components/DiagnosticsSection";
import { DocumentsSection } from "./components/DocumentsSection";
import { EstimateSection } from "./components/EstimateSection";
import { OrderPartsSection } from "./components/OrderPartsSection";
import { OrderTimeline } from "./components/OrderTimeline";
import { ReopenDialog } from "./components/ReopenDialog";
import { StatusActions } from "./components/StatusActions";
import { StatusBadge } from "./components/StatusBadge";
import { WorksSection } from "./components/WorksSection";

export function OrderCardPage() {
  const { id } = useParams();
  const orderId = Number(id);
  const queryClient = useQueryClient();
  const toast = useToast();
  const { data: user } = useMe();

  const [assignOpen, setAssignOpen] = useState(false);
  const [reopenOpen, setReopenOpen] = useState(false);
  const [cancelOpen, setCancelOpen] = useState(false);
  const [cancelReason, setCancelReason] = useState("");
  const [cancelError, setCancelError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const { data: order, isLoading, isError, error, refetch } = useQuery({
    queryKey: queryKeys.order(orderId),
    queryFn: () => getOrder(orderId),
    enabled: Number.isFinite(orderId),
  });

  const { data: masters = [] } = useQuery({
    queryKey: queryKeys.masters,
    queryFn: listMasters,
  });

  const refresh = async () => {
    await queryClient.invalidateQueries({ queryKey: queryKeys.order(orderId) });
    await queryClient.invalidateQueries({ queryKey: queryKeys.orders });
    await queryClient.invalidateQueries({
      queryKey: queryKeys.orderHistory(orderId),
    });
  };

  const doTransition = async (status: OrderStatus) => {
    setBusy(true);
    try {
      await changeStatus(orderId, status);
      await refresh();
      toast.success("Статус заявки обновлён");
    } catch (caught) {
      toast.error(
        caught instanceof ApiError
          ? caught.message
          : "Не удалось изменить статус",
      );
    } finally {
      setBusy(false);
    }
  };

  const confirmCancel = async () => {
    if (!cancelReason.trim()) {
      setCancelError("Укажите причину отмены");
      return;
    }
    setBusy(true);
    try {
      await changeStatus(orderId, "cancelled", cancelReason.trim());
      await refresh();
      setCancelOpen(false);
      setCancelReason("");
      toast.success("Заявка отменена");
    } catch (caught) {
      setCancelError(
        caught instanceof ApiError ? caught.message : "Не удалось отменить заявку",
      );
    } finally {
      setBusy(false);
    }
  };

  const removeMaster = async (assignmentId: number) => {
    setBusy(true);
    try {
      await unassignMaster(orderId, assignmentId);
      await refresh();
      toast.success("Мастер снят с заявки");
    } catch (caught) {
      toast.error(
        caught instanceof ApiError ? caught.message : "Не удалось снять мастера",
      );
    } finally {
      setBusy(false);
    }
  };

  if (isLoading) {
    return <Spinner />;
  }

  if (isError || !order) {
    return (
      <ErrorState
        message={error instanceof Error ? error.message : "Заявка не найдена"}
        onRetry={() => void refetch()}
      />
    );
  }

  const canManage = user?.role !== "master";
  const canReopen =
    canManage && (order.status === "issued" || order.status === "cancelled");

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={order.number}
        description={`Создана ${formatDateTime(order.created_at)}`}
        actions={<StatusBadge status={order.status} />}
      />

      <Card title="Заявка">
        <dl className="grid gap-3 text-sm sm:grid-cols-2">
          <div>
            <dt className="text-[var(--color-muted)]">Клиент</dt>
            <dd className="mt-0.5">
              {canManage ? (
                <Link
                  to={`/clients/${order.client.id}`}
                  className="font-medium text-[var(--color-primary)] hover:underline"
                >
                  {order.client.full_name}
                </Link>
              ) : (
                <span className="font-medium">{order.client.full_name}</span>
              )}
              <span className="ml-2 text-[var(--color-muted)]">
                {order.client.phone}
              </span>
            </dd>
          </div>
          <div>
            <dt className="text-[var(--color-muted)]">Устройство</dt>
            <dd className="mt-0.5">
              {canManage ? (
                <Link
                  to={`/devices/${order.device.id}`}
                  className="font-medium text-[var(--color-primary)] hover:underline"
                >
                  {order.device.brand} {order.device.model}
                </Link>
              ) : (
                <span className="font-medium">
                  {order.device.brand} {order.device.model}
                </span>
              )}
            </dd>
          </div>
          <div className="sm:col-span-2">
            <dt className="text-[var(--color-muted)]">Заявленная проблема</dt>
            <dd className="mt-0.5 whitespace-pre-wrap">{order.reported_problem}</dd>
          </div>
          <div>
            <dt className="text-[var(--color-muted)]">Состояние при приёме</dt>
            <dd className="mt-0.5 whitespace-pre-wrap">
              {order.intake_condition ?? "—"}
            </dd>
          </div>
          <div>
            <dt className="text-[var(--color-muted)]">Комплектность</dt>
            <dd className="mt-0.5 whitespace-pre-wrap">
              {order.accessories ?? "—"}
            </dd>
          </div>
          {order.cancel_reason ? (
            <div className="sm:col-span-2">
              <dt className="text-[var(--color-muted)]">Причина отмены</dt>
              <dd className="mt-0.5 whitespace-pre-wrap">{order.cancel_reason}</dd>
            </div>
          ) : null}
        </dl>
      </Card>

      <Card
        title="Действия"
        actions={
          canReopen ? (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setReopenOpen(true)}
            >
              Открыть повторно
            </Button>
          ) : undefined
        }
      >
        <StatusActions
          order={order}
          busy={busy}
          onTransition={doTransition}
          onCancel={() => {
            setCancelError(null);
            setCancelOpen(true);
          }}
        />
        <p className="mt-3 text-[13px] text-[var(--color-muted)]">
          Доступные переходы проверяет сервер: {ORDER_STATUS_LABELS[order.status]}.
        </p>
      </Card>

      <Card
        title="Мастера"
        description="Основной мастер — первый в списке."
        actions={
          canManage ? (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setAssignOpen(true)}
            >
              Назначить мастера
            </Button>
          ) : undefined
        }
      >
        {order.masters.length === 0 ? (
          <p className="text-sm text-[var(--color-muted)]">
            Мастера ещё не назначены.
          </p>
        ) : (
          <ul className="flex flex-col divide-y divide-[var(--color-border)]">
            {order.masters.map((master) => (
              <li
                key={master.assignment_id}
                className="flex flex-wrap items-center justify-between gap-2 py-2 first:pt-0 last:pb-0"
              >
                <span className="text-sm">
                  {master.full_name}
                  {master.is_primary ? (
                    <span className="ml-2 text-[12px] text-[var(--color-muted)]">
                      основной
                    </span>
                  ) : null}
                </span>
                {canManage ? (
                  <Button
                    variant="ghost"
                    size="sm"
                    disabled={busy}
                    onClick={() => void removeMaster(master.assignment_id)}
                  >
                    Снять
                  </Button>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card title="Диагностика">
        <DiagnosticsSection order={order} />
      </Card>

      <Card title="Работы">
        <WorksSection order={order} masters={masters} />
      </Card>

      <Card
        title="Стоимость"
        description="Предложение мастера и согласование менеджера."
      >
        <EstimateSection order={order} />
      </Card>

      <FinanceSection orderId={order.id} />

      <Card
        title="Детали"
        description="Запрос мастера и подтверждение списания менеджером."
      >
        <OrderPartsSection order={order} />
      </Card>

      <Card
        title="Фотографии"
        description="Снимки устройства до и после ремонта."
      >
        <AttachmentsSection orderId={order.id} />
      </Card>

      <Card title="Документы">
        <DocumentsSection orderId={order.id} status={order.status} />
      </Card>

      <Card title="История статусов">
        <OrderTimeline orderId={order.id} />
      </Card>

      <AssignMasterModal
        open={assignOpen}
        orderId={order.id}
        masters={masters}
        assigned={order.masters}
        onClose={() => setAssignOpen(false)}
      />

      <ReopenDialog
        open={reopenOpen}
        orderId={order.id}
        onClose={() => setReopenOpen(false)}
      />

      <Modal
        open={cancelOpen}
        title="Отменить заявку"
        onClose={() => setCancelOpen(false)}
      >
        <div className="flex flex-col gap-4">
          <p className="text-sm text-[var(--color-muted)]">
            Отмена необратима для обычного цикла. Если по заявке есть оплата,
            сначала оформите возврат.
          </p>
          <Textarea
            label="Причина отмены"
            required
            rows={3}
            value={cancelReason}
            onChange={(event) => setCancelReason(event.target.value)}
            error={cancelError ?? undefined}
          />
          <div className="flex justify-end gap-2">
            <Button
              variant="secondary"
              onClick={() => setCancelOpen(false)}
              disabled={busy}
            >
              Отмена
            </Button>
            <Button variant="danger" loading={busy} onClick={confirmCancel}>
              Отменить заявку
            </Button>
          </div>
        </div>
      </Modal>

      <p className="text-[12px] text-[var(--color-muted)]">
        Последнее изменение: {formatDate(order.created_at)} · диагностик:{" "}
        {order.diagnostics_count}
      </p>
    </div>
  );
}
