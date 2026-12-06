import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { ApiError } from "../../../api/client";
import { addDiagnostic } from "../../../api/orders";
import { Button, Input, Textarea, useToast } from "../../../components/ui";
import { queryKeys } from "../../../lib/queryKeys";

interface DiagnosticFormProps {
  orderId: number;
  onDone: () => void;
}

export function DiagnosticForm({ orderId, onDone }: DiagnosticFormProps) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [description, setDescription] = useState("");
  const [findings, setFindings] = useState("");
  const [proposedWorks, setProposedWorks] = useState("");
  const [neededParts, setNeededParts] = useState("");
  const [estimatedCost, setEstimatedCost] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const submit = async () => {
    if (!description.trim()) {
      setError("Опишите результат диагностики");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await addDiagnostic(orderId, {
        description: description.trim(),
        findings: findings.trim(),
        proposed_works: proposedWorks.trim(),
        needed_parts: neededParts.trim(),
        estimated_cost: estimatedCost.trim() || null,
      });
      await queryClient.invalidateQueries({
        queryKey: queryKeys.diagnostics(orderId),
      });
      await queryClient.invalidateQueries({ queryKey: queryKeys.order(orderId) });
      toast.success("Диагностика добавлена");
      onDone();
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Не удалось сохранить диагностику",
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="flex flex-col gap-4 rounded-[var(--radius-md)] border border-[var(--color-border)] p-4">
      <Textarea
        label="Описание"
        required
        rows={3}
        value={description}
        onChange={(event) => setDescription(event.target.value)}
        placeholder="Что обнаружено при осмотре"
        error={error ?? undefined}
      />
      <Textarea
        label="Найденные неисправности"
        rows={2}
        value={findings}
        onChange={(event) => setFindings(event.target.value)}
      />
      <Textarea
        label="Предлагаемые работы"
        rows={2}
        value={proposedWorks}
        onChange={(event) => setProposedWorks(event.target.value)}
      />
      <Textarea
        label="Необходимые запчасти"
        rows={2}
        value={neededParts}
        onChange={(event) => setNeededParts(event.target.value)}
      />
      <Input
        label="Предварительная стоимость, ₽"
        inputMode="decimal"
        value={estimatedCost}
        onChange={(event) => setEstimatedCost(event.target.value)}
        hint="Не влияет на итоговую стоимость заявки."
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
