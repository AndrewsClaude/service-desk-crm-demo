import { useState } from "react";

import { ApiError } from "../../../api/client";
import { rejectEstimate } from "../../../api/orders";
import type { Estimate } from "../../../api/types";
import { Button, Modal, Textarea } from "../../../components/ui";

interface EstimateDecisionDialogProps {
  open: boolean;
  estimate: Estimate | null;
  onClose: () => void;
  onRejected: () => void;
}

export function EstimateDecisionDialog({
  open,
  estimate,
  onClose,
  onRejected,
}: EstimateDecisionDialogProps) {
  const [comment, setComment] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const close = () => {
    if (saving) {
      return;
    }
    setComment("");
    setError(null);
    onClose();
  };

  const submit = async () => {
    if (!estimate) {
      return;
    }
    if (!comment.trim()) {
      setError("Укажите причину отклонения");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await rejectEstimate(estimate.id, comment);
      setComment("");
      onRejected();
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Не удалось отклонить оценку",
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal open={open} title="Отклонить стоимость" onClose={close}>
      <div className="flex flex-col gap-4">
        <Textarea
          label="Комментарий"
          required
          rows={3}
          value={comment}
          onChange={(event) => setComment(event.target.value)}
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
