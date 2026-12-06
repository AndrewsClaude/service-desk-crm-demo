import type { Payment } from "../../../api/types";
import { Button } from "../../../components/ui";
import { formatDateTime, formatMoney } from "../../../lib/format";
import { RefundsList } from "./RefundsList";

const METHOD_LABELS = {
  cash: "Наличные",
  card: "Карта",
  transfer: "Перевод",
};

interface PaymentsListProps {
  payments: Payment[];
  canRefund: boolean;
  onRefund: (payment: Payment, available: number) => void;
}

export function PaymentsList({
  payments,
  canRefund,
  onRefund,
}: PaymentsListProps) {
  if (payments.length === 0) {
    return (
      <p className="text-sm text-[var(--color-muted)]">
        Платежей пока нет.
      </p>
    );
  }

  return (
    <ul className="flex flex-col divide-y divide-[var(--color-border)]">
      {payments.map((payment) => {
        const refunded = payment.refunds.reduce(
          (total, refund) => total + Number(refund.amount),
          0,
        );
        const available = Number(payment.amount) - refunded;
        return (
          <li key={payment.id} className="py-3 text-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <span className="font-medium">
                  {formatMoney(payment.amount)}
                </span>{" "}
                <span className="text-[var(--color-muted)]">
                  · {METHOD_LABELS[payment.method]} ·{" "}
                  {formatDateTime(payment.paid_at)} ·{" "}
                  {payment.created_by.full_name}
                </span>
              </div>
              {canRefund && available > 0 ? (
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => onRefund(payment, available)}
                >
                  Возврат
                </Button>
              ) : null}
            </div>
            {payment.comment ? (
              <p className="mt-1 text-[13px] text-[var(--color-muted)]">
                {payment.comment}
              </p>
            ) : null}
            <RefundsList refunds={payment.refunds} />
          </li>
        );
      })}
    </ul>
  );
}
