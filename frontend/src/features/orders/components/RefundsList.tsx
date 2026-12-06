import type { Refund } from "../../../api/types";
import { formatDateTime, formatMoney } from "../../../lib/format";

interface RefundsListProps {
  refunds: Refund[];
}

export function RefundsList({ refunds }: RefundsListProps) {
  if (refunds.length === 0) {
    return null;
  }
  return (
    <ul className="mt-2 flex flex-col gap-1 border-l-2 border-[var(--color-danger)] pl-3 text-[13px]">
      {refunds.map((refund) => (
        <li key={refund.id} className="text-[var(--color-muted)]">
          <span className="font-medium text-[var(--color-danger)]">
            −{formatMoney(refund.amount)}
          </span>{" "}
          · {refund.reason} · {refund.created_by.full_name} ·{" "}
          {formatDateTime(refund.created_at)}
        </li>
      ))}
    </ul>
  );
}
