import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { ApiError } from "../../../api/client";
import {
  approveOrderPart,
  cancelOrderPart,
  getOrderParts,
} from "../../../api/orders";
import type { OrderCard, OrderPartItem } from "../../../api/types";
import {
  Badge,
  Button,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  Spinner,
  useToast,
} from "../../../components/ui";
import { formatMoney } from "../../../lib/format";
import { queryKeys } from "../../../lib/queryKeys";
import { useMe } from "../../auth/useMe";
import { PartDecisionDialog } from "./PartDecisionDialog";
import { PartsRequestForm } from "./PartsRequestForm";

const STATUS_LABELS = {
  pending: "Ожидает подтверждения",
  approved: "Подтверждена",
  rejected: "Отклонена",
  cancelled: "Отменена",
};

const STATUS_TONES = {
  pending: "warning",
  approved: "success",
  rejected: "danger",
  cancelled: "neutral",
} as const;

const CLOSED = new Set(["ready", "issued", "cancelled"]);

interface OrderPartsSectionProps {
  order: OrderCard;
}

export function OrderPartsSection({ order }: OrderPartsSectionProps) {
  const { data: user } = useMe();
  const queryClient = useQueryClient();
  const toast = useToast();
  const [formOpen, setFormOpen] = useState(false);
  const [approveTarget, setApproveTarget] = useState<OrderPartItem | null>(
    null,
  );
  const [rejectTarget, setRejectTarget] = useState<OrderPartItem | null>(
    null,
  );
  const [cancelTarget, setCancelTarget] = useState<OrderPartItem | null>(
    null,
  );
  const [busy, setBusy] = useState(false);

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: queryKeys.orderParts(order.id),
    queryFn: () => getOrderParts(order.id),
  });

  const refresh = async () => {
    await queryClient.invalidateQueries({
      queryKey: queryKeys.orderParts(order.id),
    });
    await queryClient.invalidateQueries({ queryKey: queryKeys.order(order.id) });
    await queryClient.invalidateQueries({ queryKey: queryKeys.parts });
  };

  const closed = CLOSED.has(order.status);
  const isMaster = user?.role === "master";
  const assigned = order.masters.some((master) => master.id === user?.id);
  const canRequest =
    !closed && Boolean(user) && (!isMaster || assigned);
  const canDecide =
    !closed && (user?.role === "director" || user?.role === "manager");
  const items = data?.items ?? [];

  const approve = async () => {
    if (!approveTarget) {
      return;
    }
    setBusy(true);
    try {
      await approveOrderPart(order.id, approveTarget.id);
      setApproveTarget(null);
      await refresh();
      toast.success("Запчасть подтверждена и списана");
    } catch (caught) {
      toast.error(
        caught instanceof ApiError
          ? caught.message
          : "Не удалось подтвердить запчасть",
      );
    } finally {
      setBusy(false);
    }
  };

  const cancel = async () => {
    if (!cancelTarget) {
      return;
    }
    setBusy(true);
    try {
      await cancelOrderPart(order.id, cancelTarget.id);
      setCancelTarget(null);
      await refresh();
      toast.success("Запрос отменён");
    } catch (caught) {
      toast.error(
        caught instanceof ApiError ? caught.message : "Не удалось отменить",
      );
    } finally {
      setBusy(false);
    }
  };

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
          title="Запчасти ещё не запрошены"
          description="Мастер запрашивает деталь, менеджер подтверждает списание со склада."
          action={
            canRequest ? (
              <Button onClick={() => setFormOpen(true)}>Запросить списание</Button>
            ) : undefined
          }
        />
      ) : (
        <div className="overflow-x-auto">
          <table className="table-cards table-parts w-full min-w-[760px] text-left text-sm">
            <thead className="border-b border-[var(--color-border)] text-[13px] text-[var(--color-muted)]">
              <tr>
                <th className="py-2 pr-4 font-medium">Деталь</th>
                <th className="py-2 pr-4 font-medium">Кол-во</th>
                <th className="py-2 pr-4 font-medium">Цена продажи</th>
                <th className="py-2 pr-4 font-medium">Сумма</th>
                <th className="py-2 pr-4 font-medium">Статус</th>
                <th className="py-2 pr-4 font-medium">Кто запросил</th>
                <th className="py-2 font-medium" />
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr
                  key={item.id}
                  className="border-b border-[var(--color-border)] last:border-0"
                >
                  <td className="py-3 pr-4">
                    <div className="font-medium">{item.part.name}</div>
                    <div className="text-[12px] text-[var(--color-muted)]">
                      {item.part.sku}
                    </div>
                  </td>
                  <td className="py-3 pr-4">{item.quantity}</td>
                  <td className="py-3 pr-4">
                    {formatMoney(item.unit_sale_price)}
                  </td>
                  <td className="py-3 pr-4">
                    {formatMoney(
                      Number(item.unit_sale_price) * item.quantity,
                    )}
                  </td>
                  <td className="py-3 pr-4">
                    <Badge tone={STATUS_TONES[item.status]}>
                      {STATUS_LABELS[item.status]}
                    </Badge>
                    {item.status === "pending" ? (
                      <span className="mt-1 block text-[12px] text-[var(--color-warning)]">
                        Остаток уменьшится после подтверждения
                      </span>
                    ) : null}
                  </td>
                  <td className="py-3 pr-4">
                    {item.requested_by.full_name}
                  </td>
                  <td className="py-3 text-right">
                    {item.status === "pending" && canDecide ? (
                      <div className="flex justify-end gap-2">
                        <Button
                          size="sm"
                          disabled={busy}
                          onClick={() => setApproveTarget(item)}
                        >
                          Подтвердить
                        </Button>
                        <Button
                          size="sm"
                          variant="danger"
                          disabled={busy}
                          onClick={() => setRejectTarget(item)}
                        >
                          Отклонить
                        </Button>
                      </div>
                    ) : null}
                    {item.status === "pending" &&
                    !closed &&
                    !canDecide &&
                    isMaster ? (
                      <Button
                        size="sm"
                        variant="ghost"
                        disabled={busy}
                        onClick={() => setCancelTarget(item)}
                      >
                        Отменить
                      </Button>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {canRequest && formOpen ? (
        <PartsRequestForm
          orderId={order.id}
          onDone={() => {
            setFormOpen(false);
            void refresh();
          }}
        />
      ) : null}

      {canRequest && !formOpen && items.length > 0 ? (
        <div>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => setFormOpen(true)}
          >
            Запросить списание
          </Button>
        </div>
      ) : null}

      <ConfirmDialog
        open={Boolean(approveTarget)}
        title="Подтвердить запчасть"
        description={
          approveTarget
            ? `${approveTarget.part.name} × ${approveTarget.quantity}. Остаток уменьшится сразу после подтверждения.`
            : ""
        }
        confirmLabel="Подтвердить"
        danger={false}
        loading={busy}
        onConfirm={() => void approve()}
        onClose={() => setApproveTarget(null)}
      />

      <ConfirmDialog
        open={Boolean(cancelTarget)}
        title="Отменить запрос"
        description="Запрос будет отменён, остаток не изменится."
        confirmLabel="Отменить запрос"
        loading={busy}
        onConfirm={() => void cancel()}
        onClose={() => setCancelTarget(null)}
      />

      <PartDecisionDialog
        open={Boolean(rejectTarget)}
        orderId={order.id}
        item={rejectTarget}
        onClose={() => setRejectTarget(null)}
        onRejected={() => {
          setRejectTarget(null);
          void refresh();
          toast.success("Запрос отклонён");
        }}
      />
    </div>
  );
}
