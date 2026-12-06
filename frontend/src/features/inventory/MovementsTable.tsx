import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import { listMovements } from "../../api/inventory";
import { ErrorState, Spinner } from "../../components/ui";
import { formatDateTime } from "../../lib/format";
import { queryKeys } from "../../lib/queryKeys";

const TYPE_LABELS = {
  receipt: "Поступление",
  write_off: "Списание",
  adjustment: "Корректировка",
};

interface MovementsTableProps {
  partId: number;
}

export function MovementsTable({ partId }: MovementsTableProps) {
  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: queryKeys.movements(partId),
    queryFn: () => listMovements(partId),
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
    return (
      <p className="text-sm text-[var(--color-muted)]">
        Движений пока нет. Оформите поступление, чтобы увидеть историю.
      </p>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="table-cards table-movements w-full min-w-[720px] text-left text-sm">
        <thead className="border-b border-[var(--color-border)] text-[13px] text-[var(--color-muted)]">
          <tr>
            <th className="py-2 pr-4 font-medium">Дата</th>
            <th className="py-2 pr-4 font-medium">Тип</th>
            <th className="py-2 pr-4 font-medium">Количество</th>
            <th className="py-2 pr-4 font-medium">Заявка</th>
            <th className="py-2 pr-4 font-medium">Пользователь</th>
            <th className="py-2 font-medium">Комментарий</th>
          </tr>
        </thead>
        <tbody>
          {data.items.map((movement) => (
            <tr
              key={movement.id}
              className="border-b border-[var(--color-border)] last:border-0"
            >
              <td className="py-3 pr-4 text-[var(--color-muted)]">
                {formatDateTime(movement.created_at)}
              </td>
              <td className="py-3 pr-4">
                {TYPE_LABELS[movement.type]}
              </td>
              <td
                className={`py-3 pr-4 font-medium ${
                  movement.quantity_delta > 0
                    ? "text-[var(--color-success)]"
                    : "text-[var(--color-danger)]"
                }`}
              >
                {movement.quantity_delta > 0 ? "+" : ""}
                {movement.quantity_delta}
              </td>
              <td className="py-3 pr-4">
                {movement.order_id ? (
                  <Link
                    to={`/orders/${movement.order_id}`}
                    className="text-[var(--color-primary)] hover:underline"
                  >
                    #{movement.order_id}
                  </Link>
                ) : (
                  "—"
                )}
              </td>
              <td className="py-3 pr-4">{movement.user.full_name}</td>
              <td className="py-3 text-[var(--color-muted)]">
                {movement.comment ?? "—"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
