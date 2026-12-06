import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { ApiError } from "../../../api/client";
import { proposeEstimate } from "../../../api/orders";
import { Button, Textarea, useToast } from "../../../components/ui";
import { queryKeys } from "../../../lib/queryKeys";

interface EstimateFormProps {
  orderId: number;
  onDone: () => void;
}

export function EstimateForm({ orderId, onDone }: EstimateFormProps) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [comment, setComment] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const submit = async () => {
    setSaving(true);
    setError(null);
    try {
      await proposeEstimate(orderId, comment);
      await queryClient.invalidateQueries({
        queryKey: queryKeys.estimates(orderId),
      });
      await queryClient.invalidateQueries({ queryKey: queryKeys.order(orderId) });
      toast.success("Стоимость предложена");
      onDone();
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Не удалось предложить стоимость",
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="flex flex-col gap-4 rounded-[var(--radius-md)] border border-[var(--color-border)] p-4">
      <p className="text-sm text-[var(--color-muted)]">
        Сервер сложит выполненные работы и утверждённые детали. Предложение
        уйдёт менеджеру на согласование.
      </p>
      <Textarea
        label="Комментарий для менеджера"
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
          Предложить
        </Button>
      </div>
    </div>
  );
}
