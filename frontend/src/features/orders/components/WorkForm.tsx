import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { ApiError } from "../../../api/client";
import { addWork, updateWork } from "../../../api/orders";
import type { UserOption, Work } from "../../../api/types";
import {
  Button,
  Input,
  Select,
  Textarea,
  useToast,
} from "../../../components/ui";
import { queryKeys } from "../../../lib/queryKeys";

interface WorkFormProps {
  orderId: number;
  masters: UserOption[];
  work?: Work | null;
  isMaster: boolean;
  onDone: () => void;
}

function localDateTime(value?: string): string {
  const date = value ? new Date(value) : new Date();
  if (Number.isNaN(date.getTime())) {
    return new Date().toISOString().slice(0, 16);
  }
  const offset = date.getTimezoneOffset() * 60000;
  return new Date(date.getTime() - offset).toISOString().slice(0, 16);
}

export function WorkForm({
  orderId,
  masters,
  work,
  isMaster,
  onDone,
}: WorkFormProps) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [title, setTitle] = useState(work?.title ?? "");
  const [description, setDescription] = useState(work?.description ?? "");
  const [executorId, setExecutorId] = useState(
    work ? String(work.executor.id) : "",
  );
  const [performedAt, setPerformedAt] = useState(localDateTime(work?.performed_at));
  const [cost, setCost] = useState(work?.cost ?? "");
  const [comment, setComment] = useState(work?.comment ?? "");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const submit = async () => {
    if (!title.trim()) {
      setError("Введите название работы");
      return;
    }
    if (!work && !isMaster && !executorId) {
      setError("Выберите исполнителя");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const performedIso = performedAt
        ? new Date(performedAt).toISOString()
        : undefined;
      if (work) {
        await updateWork(work.id, {
          title: title.trim(),
          description: description.trim() || null,
          performed_at: performedIso,
          cost: cost.trim() || "0",
          comment: comment.trim() || null,
        });
        toast.success("Работа обновлена");
      } else {
        await addWork(orderId, {
          title: title.trim(),
          description: description.trim() || null,
          executor_id: isMaster ? undefined : Number(executorId),
          performed_at: performedIso,
          cost: cost.trim() || "0",
          comment: comment.trim() || null,
        });
        toast.success("Работа добавлена");
      }
      await queryClient.invalidateQueries({ queryKey: queryKeys.works(orderId) });
      await queryClient.invalidateQueries({ queryKey: queryKeys.order(orderId) });
      onDone();
    } catch (caught) {
      setError(
        caught instanceof ApiError ? caught.message : "Не удалось сохранить работу",
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="flex flex-col gap-4 rounded-[var(--radius-md)] border border-[var(--color-border)] p-4">
      <Input
        label="Название работы"
        required
        value={title}
        onChange={(event) => setTitle(event.target.value)}
        error={error ?? undefined}
      />
      <Textarea
        label="Описание"
        rows={2}
        value={description}
        onChange={(event) => setDescription(event.target.value)}
      />
      {isMaster ? null : (
        <Select
          label="Исполнитель"
          required
          value={executorId}
          onChange={(event) => setExecutorId(event.target.value)}
        >
          <option value="">Выберите мастера</option>
          {masters.map((master) => (
            <option key={master.id} value={String(master.id)}>
              {master.full_name}
            </option>
          ))}
        </Select>
      )}
      <Input
        label="Выполнена"
        type="datetime-local"
        value={performedAt}
        onChange={(event) => setPerformedAt(event.target.value)}
      />
      <Input
        label="Стоимость, ₽"
        inputMode="decimal"
        value={cost}
        onChange={(event) => setCost(event.target.value)}
      />
      <Textarea
        label="Комментарий"
        rows={2}
        value={comment}
        onChange={(event) => setComment(event.target.value)}
      />
      <div className="flex justify-end gap-2">
        <Button variant="secondary" onClick={onDone} disabled={saving}>
          Отмена
        </Button>
        <Button loading={saving} onClick={submit}>
          Сохранить
        </Button>
      </div>
    </div>
  );
}
