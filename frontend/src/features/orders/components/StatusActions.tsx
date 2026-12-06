import type { OrderCard, OrderStatus } from "../../../api/types";
import { Button } from "../../../components/ui";
import { ORDER_STATUS_LABELS } from "../../../lib/statusLabels";

interface StatusActionsProps {
  order: OrderCard;
  busy: boolean;
  onTransition: (status: OrderStatus) => void;
  onCancel: () => void;
}

export function StatusActions({
  order,
  busy,
  onTransition,
  onCancel,
}: StatusActionsProps) {
  const transitions = order.available_transitions.filter(
    (status) => status !== "cancelled",
  );

  if (transitions.length === 0 && !order.available_transitions.includes("cancelled")) {
    return (
      <p className="text-sm text-[var(--color-muted)]">
        Для вашей роли нет доступных переходов.
      </p>
    );
  }

  return (
    <div className="flex flex-wrap gap-2">
      {transitions.map((status) => (
        <Button
          key={status}
          size="sm"
          loading={busy}
          onClick={() => onTransition(status)}
        >
          {ORDER_STATUS_LABELS[status]}
        </Button>
      ))}
      {order.available_transitions.includes("cancelled") ? (
        <Button variant="danger" size="sm" disabled={busy} onClick={onCancel}>
          Отменить заявку
        </Button>
      ) : null}
    </div>
  );
}
