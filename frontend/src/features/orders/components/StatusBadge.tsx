import type { OrderStatus } from "../../../api/types";
import { Badge } from "../../../components/ui";
import {
  ORDER_STATUS_LABELS,
  ORDER_STATUS_TONES,
} from "../../../lib/statusLabels";

export function StatusBadge({ status }: { status: OrderStatus }) {
  return (
    <Badge tone={ORDER_STATUS_TONES[status]}>{ORDER_STATUS_LABELS[status]}</Badge>
  );
}
