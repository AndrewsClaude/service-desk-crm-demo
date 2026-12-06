import { useState } from "react";

import { ApiError } from "../../../api/client";
import { addRefund } from "../../../api/finance";
import type { Payment } from "../../../api/types";
import {
  Button,
  Input,
  Modal,
  Textarea,
  useToast,
} from "../../../components/ui";
import { formatMoney } from "../../../lib/format";

interface RefundDialogProps {
  open: boolean;
  payment: Payment | null;
  available: number;
  onClose: () => void;
  onRefunded: () => void;
}

export function RefundDialog({
  open,
  payment,
  available,
  onClose,
  onRefunded,
}: RefundDialogProps) {
  const toast = useToast();
  const [amount, setAmount] = useState("");
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [key, setKey] = useState(() => crypto.randomUUID());

  const close = () => {
    if (saving) {
      return;
    }
    setAmount("");
    setReason("");
    setError(null);
    setKey(crypto.randomUUID());
    onClose();
  };

  const submit = async () => {
    if (!payment) {
      return;
    }
    const numeric = Number(amount);
    if (!Number.isFinite(numeric) || numeric <= 0) {
      setError("Сумма должна быть больше нуля");
      return;
    }
    if (reason.trim().length < 5) {
      setError("Причина должна быть от 5 до 500 символов");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await addRefund(
        payment.id,
        { amount: amount.trim(), reason: reason.trim() },
        key,
      );
      toast.success("Возврат оформлен");
      setAmount("");
      setReason("");
      onRefunded();
    } catch (caught) {
      if (
        caught instanceof ApiError &&
        caught.code === "refund_exceeds_payment"
      ) {
        const details = caught.details as unknown as {
          available?: string;
        };
        setError(
          details?.available
            ? `Доступно к возврату: ${formatMoney(details.available)}`
            : caught.message,
        );
      } else {
        setError(
          caught instanceof ApiError
            ? caught.message
            : "Не удалось оформить возврат",
        );
      }
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal open={open} title="Возврат по платежу" onClose={close}>
      <div className="flex flex-col gap-4">
        <p className="text-sm text-[var(--color-muted)]">
          Платёж {payment ? formatMoney(payment.amount) : ""}. Доступно к
          возврату: {formatMoney(available)}.
        </p>
        <Input
          label="Сумма возврата, ₽"
          required
          inputMode="decimal"
          value={amount}
          onChange={(event) => setAmount(event.target.value)}
        />
        <Textarea
          label="Причина"
          required
          rows={3}
          value={reason}
          onChange={(event) => setReason(event.target.value)}
          error={error ?? undefined}
        />
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={close} disabled={saving}>
            Отмена
          </Button>
          <Button variant="danger" loading={saving} onClick={submit}>
            Оформить возврат
          </Button>
        </div>
      </div>
    </Modal>
  );
}
