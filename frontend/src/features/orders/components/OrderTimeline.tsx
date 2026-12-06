import { useQuery } from "@tanstack/react-query";

import { getHistory } from "../../../api/orders";
import { EmptyState, ErrorState, Spinner } from "../../../components/ui";
import { formatDateTime } from "../../../lib/format";
import { queryKeys } from "../../../lib/queryKeys";
import { ORDER_STATUS_LABELS } from "../../../lib/statusLabels";

export function OrderTimeline({ orderId }: { orderId: number }) {
  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: queryKeys.orderHistory(orderId),
    queryFn: () => getHistory(orderId),
  });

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

  if (data.items.length === 0) {
    return <EmptyState title="История пока пуста" />;
  }

  return (
    <ol className="flex flex-col gap-4">
      {data.items.map((item, index) => (
        <li key={index} className="border-l-2 border-[var(--color-primary-soft)] pl-4">
          <p className="text-sm font-medium">
            {item.from_status
              ? `${ORDER_STATUS_LABELS[item.from_status]} → `
              : ""}
            {ORDER_STATUS_LABELS[item.to_status]}
          </p>
          <p className="mt-0.5 text-[13px] text-[var(--color-muted)]">
            {item.changed_by.full_name} · {formatDateTime(item.created_at)}
          </p>
          {item.comment ? (
            <p className="mt-1 whitespace-pre-wrap text-sm">{item.comment}</p>
          ) : null}
        </li>
      ))}
    </ol>
  );
}
