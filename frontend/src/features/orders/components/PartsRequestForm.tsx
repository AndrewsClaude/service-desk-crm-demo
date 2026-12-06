import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { ApiError } from "../../../api/client";
import { listParts } from "../../../api/inventory";
import { requestOrderPart } from "../../../api/orders";
import { queryKeys } from "../../../lib/queryKeys";
import {
  Button,
  Input,
  Select,
  Spinner,
  useToast,
} from "../../../components/ui";
import { formatMoney } from "../../../lib/format";

interface PartsRequestFormProps {
  orderId: number;
  onDone: () => void;
}

export function PartsRequestForm({ orderId, onDone }: PartsRequestFormProps) {
  const toast = useToast();
  const [partId, setPartId] = useState("");
  const [quantity, setQuantity] = useState("1");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: [...queryKeys.parts, "request"],
    queryFn: () => listParts({ page: 1, pageSize: 100, isActive: true }),
  });

  const items = data?.items ?? [];
  const selected = items.find((part) => String(part.id) === partId) ?? null;

  const submit = async () => {
    if (!selected) {
      setError("Выберите запчасть");
      return;
    }
    const amount = Number(quantity);
    if (!Number.isInteger(amount) || amount <= 0) {
      setError("Количество должно быть больше нуля");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await requestOrderPart(orderId, selected.id, amount);
      toast.success("Запрос детали отправлен");
      onDone();
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Не удалось запросить деталь",
      );
    } finally {
      setSaving(false);
    }
  };

  if (isLoading) {
    return <Spinner />;
  }

  if (items.length === 0) {
    return (
      <p className="text-sm text-[var(--color-muted)]">
        На складе нет активных позиций. Сначала создайте и примите запчасть.
      </p>
    );
  }

  return (
    <div className="flex flex-col gap-4 rounded-[var(--radius-md)] border border-[var(--color-border)] p-4">
      <Select
        label="Запчасть"
        required
        value={partId}
        onChange={(event) => {
          setPartId(event.target.value);
          setError(null);
        }}
      >
        <option value="">Выберите позицию</option>
        {items.map((part) => (
          <option key={part.id} value={String(part.id)}>
            {part.name} · {part.sku} · остаток {part.quantity_on_hand}
          </option>
        ))}
      </Select>
      {selected ? (
        <p className="text-sm text-[var(--color-muted)]">
          Доступно {selected.quantity_on_hand} {selected.unit} · цена продажи{" "}
          {formatMoney(selected.sale_price)}. Остаток не уменьшается до
          подтверждения менеджером; если на складе не хватит деталей,
          подтверждение вернёт ошибку.
        </p>
      ) : null}
      <Input
        label="Количество"
        required
        inputMode="numeric"
        value={quantity}
        onChange={(event) => setQuantity(event.target.value)}
        error={error ?? undefined}
      />
      <div className="flex justify-end gap-2">
        <Button variant="secondary" onClick={onDone} disabled={saving}>
          Отмена
        </Button>
        <Button loading={saving} onClick={submit}>
          Запросить списание
        </Button>
      </div>
    </div>
  );
}
