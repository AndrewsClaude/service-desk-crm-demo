import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { ApiError } from "../../../api/client";
import { reopenOrder } from "../../../api/orders";
import { Button, Modal, Textarea, useToast } from "../../../components/ui";
import { queryKeys } from "../../../lib/queryKeys";

interface ReopenDialogProps {
  open: boolean;
  orderId: number;
  onClose: () => void;
  onDone?: () => void;
}

export function ReopenDialog({
  open,
  orderId,
  onClose,
  onDone,
}: ReopenDialogProps) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (open) {
      setReason("");
      setError(null);
    }
  }, [open]);

  const submit = async () => {
    if (reason.trim().length < 5) {
      setError("Причина должна быть не короче 5 символов");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await reopenOrder(orderId, reason.trim());
      await queryClient.invalidateQueries({ queryKey: queryKeys.order(orderId) });
      await queryClient.invalidateQueries({ queryKey: queryKeys.orders });
      await queryClient.invalidateQueries({
        queryKey: queryKeys.orderHistory(orderId),
      });
      toast.success("Заявка открыта повторно");
      onDone?.();
      onClose();
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Не удалось открыть заявку повторно",
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal open={open} title="Открыть заявку повторно" onClose={onClose}>
      <div className="flex flex-col gap-4">
        <p className="text-sm text-[var(--color-muted)]">
          Заявка вернётся в статус «В ремонте», дата выдачи будет очищена.
          Для повторной выдачи потребуется полная оплата.
        </p>
        <Textarea
          label="Причина"
          required
          value={reason}
          onChange={(event) => setReason(event.target.value)}
          placeholder="Почему заявка открывается повторно"
          error={error ?? undefined}
        />
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            Отмена
          </Button>
          <Button
            onClick={submit}
            loading={saving}
            disabled={reason.trim().length < 5}
          >
            Открыть повторно
          </Button>
        </div>
      </div>
    </Modal>
  );
}
