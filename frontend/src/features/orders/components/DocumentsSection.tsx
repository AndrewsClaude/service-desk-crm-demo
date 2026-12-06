import { Button } from "../../../components/ui";
import type { OrderStatus } from "../../../api/types";
import { useMe } from "../../auth/useMe";

interface DocumentsSectionProps {
  orderId: number;
  status: OrderStatus;
}

export function DocumentsSection({ orderId, status }: DocumentsSectionProps) {
  const { data: user } = useMe();
  const canAct = user?.role === "director" || user?.role === "manager";
  const canPrintAct = canAct && (status === "ready" || status === "issued");
  const canPrintReceipt = status !== "new";

  return (
    <div className="flex flex-wrap gap-2">
      {canPrintReceipt ? (
        <a
          href={`/api/orders/${orderId}/documents/receipt`}
          target="_blank"
          rel="noreferrer"
        >
          <Button variant="secondary" size="sm">
            Квитанция
          </Button>
        </a>
      ) : (
        <p className="text-sm text-[var(--color-muted)]">
          Квитанция станет доступна после приёма заявки.
        </p>
      )}
      {canPrintAct ? (
        <a
          href={`/api/orders/${orderId}/documents/act`}
          target="_blank"
          rel="noreferrer"
        >
          <Button variant="secondary" size="sm">
            Акт
          </Button>
        </a>
      ) : null}
    </div>
  );
}
