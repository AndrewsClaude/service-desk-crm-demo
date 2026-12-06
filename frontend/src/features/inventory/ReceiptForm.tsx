import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { ApiError } from "../../api/client";
import { receiveStock } from "../../api/inventory";
import type { Part } from "../../api/types";
import {
  Button,
  Input,
  Textarea,
  useToast,
} from "../../components/ui";
import { queryKeys } from "../../lib/queryKeys";

interface ReceiptFormProps {
  part: Part;
  onDone: () => void;
}

export function ReceiptForm({ part, onDone }: ReceiptFormProps) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [quantity, setQuantity] = useState("");
  const [purchasePrice, setPurchasePrice] = useState(
    part.purchase_price ?? "",
  );
  const [comment, setComment] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [key] = useState(() => crypto.randomUUID());

  const submit = async () => {
    const amount = Number(quantity);
    if (!Number.isInteger(amount) || amount <= 0) {
      setError("Количество должно быть больше нуля");
      return;
    }
    if (!purchasePrice.trim()) {
      setError("Укажите закупочную цену");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await receiveStock(
        {
          part_id: part.id,
          quantity: amount,
          unit_purchase_price: purchasePrice.trim(),
          comment: comment.trim() || null,
        },
        key,
      );
      await queryClient.invalidateQueries({ queryKey: queryKeys.parts });
      await queryClient.invalidateQueries({
        queryKey: queryKeys.part(part.id),
      });
      await queryClient.invalidateQueries({
        queryKey: queryKeys.movements(part.id),
      });
      toast.success("Поступление оформлено");
      onDone();
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Не удалось оформить поступление",
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="flex flex-col gap-4 rounded-[var(--radius-md)] border border-[var(--color-border)] p-4">
      <p className="text-sm text-[var(--color-muted)]">
        Остаток: {part.quantity_on_hand} {part.unit}. Поступление увеличит
        остаток и создаст движение.
      </p>
      <div className="grid gap-3 sm:grid-cols-2">
        <Input
          label="Количество"
          required
          inputMode="numeric"
          value={quantity}
          onChange={(event) => setQuantity(event.target.value)}
        />
        <Input
          label="Закупочная цена, ₽"
          required
          inputMode="decimal"
          value={purchasePrice}
          onChange={(event) => setPurchasePrice(event.target.value)}
        />
      </div>
      <Textarea
        label="Комментарий"
        rows={2}
        value={comment}
        onChange={(event) => setComment(event.target.value)}
        error={error ?? undefined}
      />
      <div className="flex justify-end gap-2">
        <Button variant="secondary" onClick={onDone} disabled={saving}>
          Отмена
        </Button>
        <Button loading={saving} onClick={submit}>
          Оформить поступление
        </Button>
      </div>
    </div>
  );
}
