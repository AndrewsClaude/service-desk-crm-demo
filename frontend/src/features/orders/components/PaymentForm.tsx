import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { ApiError } from "../../../api/client";
import { addPayment } from "../../../api/finance";
import type { Payment } from "../../../api/types";
import {
  Button,
  Input,
  Select,
  Textarea,
  useToast,
} from "../../../components/ui";
import { formatMoney } from "../../../lib/format";
import { queryKeys } from "../../../lib/queryKeys";

interface PaymentFormProps {
  orderId: number;
  balance: string | null;
  onDone: () => void;
}

function localDateTime(): string {
  const now = new Date();
  const offset = now.getTimezoneOffset() * 60000;
  return new Date(now.getTime() - offset).toISOString().slice(0, 16);
}

export function PaymentForm({ orderId, balance, onDone }: PaymentFormProps) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [amount, setAmount] = useState("");
  const [method, setMethod] = useState<"cash" | "card" | "transfer">("cash");
  const [paidAt, setPaidAt] = useState(localDateTime());
  const [comment, setComment] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [key] = useState(() => crypto.randomUUID());

  const submit = async () => {
    const numeric = Number(amount);
    if (!Number.isFinite(numeric) || numeric <= 0) {
      setError("Сумма должна быть больше нуля");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const payment: Payment = await addPayment(
        orderId,
        {
          amount: amount.trim(),
          method,
          paid_at: paidAt ? new Date(paidAt).toISOString() : undefined,
          comment: comment.trim() || null,
        },
        key,
      );
      await queryClient.invalidateQueries({
        queryKey: queryKeys.finance(orderId),
      });
      await queryClient.invalidateQueries({
        queryKey: queryKeys.payments(orderId),
      });
      await queryClient.invalidateQueries({
        queryKey: queryKeys.order(orderId),
      });
      void payment;
      toast.success("Платёж зафиксирован");
      onDone();
    } catch (caught) {
      setError(
        caught instanceof ApiError ? caught.message : "Не удалось добавить платёж",
      );
    } finally {
      setSaving(false);
    }
  };

  const canFillBalance =
    balance !== null && Number(balance) > 0;

  return (
    <div className="flex flex-col gap-4 rounded-[var(--radius-md)] border border-[var(--color-border)] p-4">
      {canFillBalance ? (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-[var(--radius-md)] bg-[var(--color-surface-muted)] px-3 py-2 text-sm">
          <span>
            Остаток к оплате: <strong>{formatMoney(balance)}</strong>
          </span>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => setAmount(balance)}
          >
            Оплатить остаток
          </Button>
        </div>
      ) : null}
      <div className="grid gap-3 sm:grid-cols-2">
        <Input
          label="Сумма, ₽"
          required
          inputMode="decimal"
          value={amount}
          onChange={(event) => setAmount(event.target.value)}
        />
        <Select
          label="Способ"
          value={method}
          onChange={(event) =>
            setMethod(event.target.value as "cash" | "card" | "transfer")
          }
        >
          <option value="cash">Наличные</option>
          <option value="card">Карта</option>
          <option value="transfer">Перевод</option>
        </Select>
      </div>
      <Input
        label="Дата оплаты"
        type="datetime-local"
        value={paidAt}
        onChange={(event) => setPaidAt(event.target.value)}
      />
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
          Зафиксировать оплату
        </Button>
      </div>
    </div>
  );
}
