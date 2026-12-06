import type { UserOption } from "../../../api/types";
import { ORDER_STATUS_LABELS } from "../../../lib/statusLabels";
import type { OrderStatus } from "../../../api/types";

const SELECT_CLASSES =
  "h-9 rounded-[var(--radius-md)] border border-[var(--color-border-strong)] bg-[var(--color-surface)] px-2 text-sm outline-none focus:border-[var(--color-primary)]";

interface OrderFiltersProps {
  status: OrderStatus | "";
  masterId: string;
  search: string;
  masters: UserOption[];
  onStatusChange: (value: OrderStatus | "") => void;
  onMasterChange: (value: string) => void;
  onSearchChange: (value: string) => void;
}

export function OrderFilters({
  status,
  masterId,
  search,
  masters,
  onStatusChange,
  onMasterChange,
  onSearchChange,
}: OrderFiltersProps) {
  return (
    <div className="flex flex-wrap gap-3">
      <select
        aria-label="Статус заявки"
        value={status}
        onChange={(event) =>
          onStatusChange(event.target.value as OrderStatus | "")
        }
        className={SELECT_CLASSES}
      >
        <option value="">Все статусы</option>
        {(Object.keys(ORDER_STATUS_LABELS) as OrderStatus[]).map((value) => (
          <option key={value} value={value}>
            {ORDER_STATUS_LABELS[value]}
          </option>
        ))}
      </select>
      <select
        aria-label="Мастер"
        value={masterId}
        onChange={(event) => onMasterChange(event.target.value)}
        className={SELECT_CLASSES}
      >
        <option value="">Все мастера</option>
        {masters.map((master) => (
          <option key={master.id} value={String(master.id)}>
            {master.full_name}
          </option>
        ))}
      </select>
      <input
        value={search}
        onChange={(event) => onSearchChange(event.target.value)}
        placeholder="Номер, клиент или устройство"
        aria-label="Поиск заявок"
        className="h-9 w-full max-w-xs rounded-[var(--radius-md)] border border-[var(--color-border-strong)] bg-[var(--color-surface)] px-3 text-sm outline-none focus:border-[var(--color-primary)] md:w-72"
      />
    </div>
  );
}
