import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { ApiError } from "../../../api/client";
import { assignMasters } from "../../../api/orders";
import type { OrderMaster, UserOption } from "../../../api/types";
import { Button, Modal, useToast } from "../../../components/ui";
import { queryKeys } from "../../../lib/queryKeys";

interface AssignMasterModalProps {
  open: boolean;
  orderId: number;
  masters: UserOption[];
  assigned: OrderMaster[];
  onClose: () => void;
}

export function AssignMasterModal({
  open,
  orderId,
  masters,
  assigned,
  onClose,
}: AssignMasterModalProps) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [selected, setSelected] = useState<number[]>([]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) {
      return;
    }
    setSelected([]);
    setError(null);
  }, [open]);

  const toggle = (id: number) => {
    setSelected((current) =>
      current.includes(id)
        ? current.filter((item) => item !== id)
        : [...current, id],
    );
  };

  const submit = async () => {
    if (selected.length === 0) {
      setError("Выберите хотя бы одного мастера");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await assignMasters(orderId, selected);
      await queryClient.invalidateQueries({ queryKey: queryKeys.order(orderId) });
      await queryClient.invalidateQueries({ queryKey: queryKeys.orders });
      toast.success("Мастера назначены");
      onClose();
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Не удалось назначить мастеров",
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal open={open} title="Назначить мастеров" onClose={onClose}>
      <p className="text-sm text-[var(--color-muted)]">
        Отметьте сотрудников, которые будут работать над заявкой.
      </p>
      <div className="mt-4 flex max-h-64 flex-col gap-2 overflow-y-auto">
        {masters.length === 0 ? (
          <p className="text-sm text-[var(--color-muted)]">
            Активных мастеров нет.
          </p>
        ) : (
          masters.map((master) => {
            const alreadyAssigned = assigned.some(
              (item) => item.id === master.id,
            );
            return (
              <label
                key={master.id}
                className="flex items-center gap-2 text-sm"
              >
                <input
                  type="checkbox"
                  checked={alreadyAssigned || selected.includes(master.id)}
                  disabled={alreadyAssigned || saving}
                  onChange={() => toggle(master.id)}
                  className="h-4 w-4"
                />
                <span>{master.full_name}</span>
                {alreadyAssigned ? (
                  <span className="text-[12px] text-[var(--color-muted)]">
                    уже назначен
                  </span>
                ) : null}
              </label>
            );
          })
        )}
      </div>
      {error ? (
        <p role="alert" className="mt-3 text-sm text-[var(--color-danger)]">
          {error}
        </p>
      ) : null}
      <div className="mt-6 flex justify-end gap-2">
        <Button variant="secondary" onClick={onClose} disabled={saving}>
          Отмена
        </Button>
        <Button loading={saving} onClick={submit}>
          Назначить
        </Button>
      </div>
    </Modal>
  );
}
