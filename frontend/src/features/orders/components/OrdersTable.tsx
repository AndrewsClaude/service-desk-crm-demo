import { Link } from "react-router-dom";

import { DEVICE_TYPE_LABELS, type OrderListItem } from "../../../api/types";
import { formatMoney, formatDate } from "../../../lib/format";
import { useMe } from "../../auth/useMe";
import { StatusBadge } from "./StatusBadge";

export function OrdersTable({ items }: { items: OrderListItem[] }) {
  const { data: user } = useMe();
  const canOpenClient = Boolean(user) && user?.role !== "master";

  return (
    <div className="overflow-x-auto">
      <table className="table-cards table-orders w-full min-w-[980px] text-left text-sm">
        <thead className="border-b border-[var(--color-border)] text-[13px] text-[var(--color-muted)]">
          <tr>
            <th className="py-2 pr-4 font-medium">Номер</th>
            <th className="py-2 pr-4 font-medium">Дата</th>
            <th className="py-2 pr-4 font-medium">Клиент</th>
            <th className="py-2 pr-4 font-medium">Устройство</th>
            <th className="py-2 pr-4 font-medium">Проблема</th>
            <th className="py-2 pr-4 font-medium">Статус</th>
            <th className="py-2 pr-4 font-medium">Мастера</th>
            <th className="py-2 font-medium">Стоимость</th>
          </tr>
        </thead>
        <tbody>
          {items.map((order) => (
            <tr
              key={order.id}
              className="border-b border-[var(--color-border)] last:border-0"
            >
              <td className="py-3 pr-4">
                <Link
                  to={`/orders/${order.id}`}
                  className="font-medium text-[var(--color-primary)] hover:underline"
                >
                  {order.number}
                </Link>
              </td>
              <td className="py-3 pr-4 text-[var(--color-muted)]">
                {formatDate(order.created_at)}
              </td>
              <td className="py-3 pr-4">
                {canOpenClient ? (
                  <Link
                    to={`/clients/${order.client.id}`}
                    className="hover:text-[var(--color-primary)] hover:underline"
                  >
                    {order.client.full_name}
                  </Link>
                ) : (
                  order.client.full_name
                )}
              </td>
              <td className="py-3 pr-4">
                {DEVICE_TYPE_LABELS[order.device.type]} {order.device.brand}{" "}
                {order.device.model}
              </td>
              <td
                className="max-w-[240px] truncate py-3 pr-4"
                title={order.reported_problem}
              >
                {order.reported_problem}
              </td>
              <td className="py-3 pr-4">
                <StatusBadge status={order.status} />
              </td>
              <td className="py-3 pr-4">
                {order.masters.length === 0
                  ? "—"
                  : order.masters.map((master) => master.full_name).join(", ")}
              </td>
              <td className="py-3">
                {order.approved_total === null
                  ? "—"
                  : formatMoney(order.approved_total)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
