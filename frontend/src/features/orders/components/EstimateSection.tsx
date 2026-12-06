import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { ApiError } from "../../../api/client";
import { approveEstimate, getEstimates } from "../../../api/orders";
import type { Estimate, EstimateStatus, OrderCard } from "../../../api/types";
import {
  Badge,
  Button,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  Spinner,
  useToast,
} from "../../../components/ui";
import { formatDateTime, formatMoney } from "../../../lib/format";
import { queryKeys } from "../../../lib/queryKeys";
import { useMe } from "../../auth/useMe";
import { EstimateDecisionDialog } from "./EstimateDecisionDialog";
import { EstimateForm } from "./EstimateForm";

const STATUS_LABELS: Record<EstimateStatus, string> = {
  pending: "Ожидает согласования",
  approved: "Утверждена",
  rejected: "Отклонена",
  superseded: "Устарела",
};

const STATUS_TONES: Record<
  EstimateStatus,
  "neutral" | "warning" | "success" | "danger"
> = {
  pending: "warning",
  approved: "success",
  rejected: "danger",
  superseded: "neutral",
};

const CLOSED = new Set(["ready", "issued", "cancelled"]);

interface EstimateSectionProps {
  order: OrderCard;
}

export function EstimateSection({ order }: EstimateSectionProps) {
  const { data: user } = useMe();
  const queryClient = useQueryClient();
  const toast = useToast();
  const [formOpen, setFormOpen] = useState(false);
  const [approveTarget, setApproveTarget] = useState<Estimate | null>(null);
  const [rejectTarget, setRejectTarget] = useState<Estimate | null>(null);
  const [busy, setBusy] = useState(false);

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: queryKeys.estimates(order.id),
    queryFn: () => getEstimates(order.id),
  });

  const refresh = async () => {
    await queryClient.invalidateQueries({
      queryKey: queryKeys.estimates(order.id),
    });
    await queryClient.invalidateQueries({ queryKey: queryKeys.order(order.id) });
  };

  const confirmApprove = async () => {
    if (!approveTarget) {
      return;
    }
    setBusy(true);
    try {
      await approveEstimate(approveTarget.id);
      await refresh();
      setApproveTarget(null);
      toast.success("Стоимость утверждена");
    } catch (caught) {
      toast.error(
        caught instanceof ApiError
          ? caught.message
          : "Не удалось утвердить стоимость",
      );
    } finally {
      setBusy(false);
    }
  };

  if (isLoading) {
    return <Spinner />;
  }

  if (isError || !data) {
    return (
      <ErrorState
        message={error instanceof Error ? error.message : "Ошибка загрузки"}
        onRetry={() => void refetch()}
      />
    );
  }

  const items = data.items;
  const latest = items[0] ?? null;
  const pending = items.find((estimate) => estimate.status === "pending") ?? null;
  const pendingParts = order.parts.filter((part) => part.status === "pending").length;
  const closed = CLOSED.has(order.status);
  const canDecide = !closed && user?.role !== "master";
  const assignedToMe = order.masters.some((master) => master.id === user?.id);
  const waitingForParts =
    !closed && pendingParts > 0 && (user?.role !== "master" || assignedToMe);
  const canPropose =
    Boolean(user) &&
    !closed &&
    !waitingForParts &&
    (user?.role !== "master" || assignedToMe);
  const worksFallback = order.works.reduce(
    (sum, work) => sum + Number(work.cost),
    0,
  );
  const partsFallback = order.parts
    .filter((part) => part.status === "approved")
    .reduce(
      (sum, part) => sum + Number(part.unit_sale_price) * part.quantity,
      0,
    );
  const worksTotal = order.finance?.works_total ?? String(worksFallback);
  const partsTotal = order.finance?.parts_total ?? String(partsFallback);
  const currentTotal =
    order.finance?.current_total ??
    String(worksFallback + partsFallback);
  const approvedTotal =
    order.finance?.approved_total ??
    items.find((estimate) => estimate.status === "approved")?.total ??
    null;

  return (
    <div className="flex flex-col gap-5">
      <dl className="grid gap-3 text-sm sm:grid-cols-2">
        <div>
          <dt className="text-[var(--color-muted)]">Работы</dt>
          <dd className="mt-0.5 font-medium">{formatMoney(worksTotal)}</dd>
        </div>
        <div>
          <dt className="text-[var(--color-muted)]">Детали</dt>
          <dd className="mt-0.5 font-medium">{formatMoney(partsTotal)}</dd>
        </div>
        <div>
          <dt className="text-[var(--color-muted)]">Итого</dt>
          <dd className="mt-0.5 font-medium">{formatMoney(currentTotal)}</dd>
        </div>
        <div>
          <dt className="text-[var(--color-muted)]">Утверждено</dt>
          <dd className="mt-0.5 font-medium">
            {formatMoney(approvedTotal)}
          </dd>
        </div>
      </dl>

      {latest ? (
        <div className="flex flex-wrap items-center gap-3">
          <Badge tone={STATUS_TONES[latest.status]}>
            {STATUS_LABELS[latest.status]}
          </Badge>
          <span className="text-sm font-medium">
            {formatMoney(latest.total)}
          </span>
          <span className="text-[13px] text-[var(--color-muted)]">
            Предложил {latest.proposed_by.full_name},{" "}
            {formatDateTime(latest.created_at)}
          </span>
        </div>
      ) : (
        <EmptyState
          title="Стоимость ещё не предложена"
          description="Мастер предлагает стоимость из выполненных работ и утверждённых деталей."
        />
      )}

      {pending && canDecide ? (
        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            disabled={busy}
            onClick={() => setApproveTarget(pending)}
          >
            Утвердить
          </Button>
          <Button
            variant="danger"
            size="sm"
            disabled={busy}
            onClick={() => setRejectTarget(pending)}
          >
            Отклонить
          </Button>
        </div>
      ) : null}

      {items.length > 0 ? (
        <div className="overflow-x-auto">
          <table className="table-cards table-estimates w-full min-w-[560px] text-left text-sm">
            <thead className="border-b border-[var(--color-border)] text-[13px] text-[var(--color-muted)]">
              <tr>
                <th className="py-2 pr-4 font-medium">Дата</th>
                <th className="py-2 pr-4 font-medium">Сумма</th>
                <th className="py-2 pr-4 font-medium">Статус</th>
                <th className="py-2 font-medium">Автор</th>
              </tr>
            </thead>
            <tbody>
              {items.map((estimate) => (
                <tr
                  key={estimate.id}
                  className="border-b border-[var(--color-border)] last:border-0"
                >
                  <td className="py-3 pr-4 text-[var(--color-muted)]">
                    {formatDateTime(estimate.created_at)}
                  </td>
                  <td className="py-3 pr-4">
                    {formatMoney(estimate.total)}
                  </td>
                  <td className="py-3 pr-4">
                    <Badge tone={STATUS_TONES[estimate.status]}>
                      {STATUS_LABELS[estimate.status]}
                    </Badge>
                    {estimate.decision_comment ? (
                      <span className="mt-1 block text-[12px] text-[var(--color-muted)]">
                        {estimate.decision_comment}
                      </span>
                    ) : null}
                  </td>
                  <td className="py-3">{estimate.proposed_by.full_name}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}

      {waitingForParts && !pending && !formOpen ? (
        <p className="text-[13px] text-[var(--color-muted)]">
          Подтвердите или отклоните запросы деталей — после этого можно предложить
          стоимость.
        </p>
      ) : null}

      {canPropose && !pending && !formOpen ? (
        <div>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => setFormOpen(true)}
          >
            Предложить стоимость
          </Button>
        </div>
      ) : null}

      {canPropose && formOpen ? (
        <EstimateForm
          orderId={order.id}
          onDone={() => setFormOpen(false)}
        />
      ) : null}

      <ConfirmDialog
        open={Boolean(approveTarget)}
        title="Утвердить стоимость"
        description={
          approveTarget
            ? `Сумма ${formatMoney(approveTarget.total)} станет итоговой для клиента.`
            : ""
        }
        confirmLabel="Утвердить"
        danger={false}
        loading={busy}
        onConfirm={() => void confirmApprove()}
        onClose={() => setApproveTarget(null)}
      />

      <EstimateDecisionDialog
        open={Boolean(rejectTarget)}
        estimate={rejectTarget}
        onClose={() => setRejectTarget(null)}
        onRejected={() => {
          setRejectTarget(null);
          void refresh();
          toast.success("Стоимость отклонена");
        }}
      />
    </div>
  );
}
