import { useState } from "react";

import { ApiError } from "../../../api/client";
import { rejectOrderPart } from "../../../api/orders";
import type { OrderPartItem } from "../../../api/types";
import { Button, Modal, Textarea } from "../../../components/ui";

interface PartDecisionDialogProps {
  open: boolean;
  orderId: number;
  item: OrderPartItem | null;
  onClose: () => void;
  onRejected: () => void;
}

export function PartDecisionDialog({
  open,
  orderId,
  item,
  onClose,
  onRejected,
}: PartDecisionDialogProps) {
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const close = () => {
    if (saving) {
      return;
    }
    setReason("");
    setError(null);
    onClose();
  };

  const submit = async () => {
    if (!item) {
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await rejectOrderPart(orderId, item.id, reason.trim());
      setReason("");
      onRejected();
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Не удалось отклонить запрос",
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal open={open} title="Отклонить запчасть" onClose={close}>
      <div className="flex flex-col gap-4">
        <p className="text-sm text-[var(--color-muted)]">
          {item ? `${item.part.name} × ${item.quantity}` : ""}. Остаток не
          изменится.
        </p>
        <Textarea
          label="Причина"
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
            Отклонить
          </Button>
        </div>
      </div>
    </Modal>
  );
}
