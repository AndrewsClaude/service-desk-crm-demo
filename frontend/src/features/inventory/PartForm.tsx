import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { ApiError } from "../../api/client";
import { createPart } from "../../api/inventory";
import { queryKeys } from "../../lib/queryKeys";
import {
  Button,
  Input,
  Textarea,
  useToast,
} from "../../components/ui";

interface PartFormProps {
  onDone: (createdId?: number) => void;
}

export function PartForm({ onDone }: PartFormProps) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [name, setName] = useState("");
  const [sku, setSku] = useState("");
  const [category, setCategory] = useState("");
  const [unit, setUnit] = useState("шт");
  const [purchasePrice, setPurchasePrice] = useState("");
  const [salePrice, setSalePrice] = useState("");
  const [minQuantity, setMinQuantity] = useState("");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const submit = async () => {
    if (!name.trim() || !sku.trim() || !category.trim()) {
      setError("Заполните наименование, артикул и категорию");
      return;
    }
    if (!purchasePrice.trim() || !salePrice.trim()) {
      setError("Укажите закупочную и продажную цену");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const created = await createPart({
        name: name.trim(),
        sku: sku.trim(),
        category: category.trim(),
        unit: unit.trim() || "шт",
        purchase_price: purchasePrice.trim(),
        sale_price: salePrice.trim(),
        min_quantity: minQuantity ? Number(minQuantity) : 0,
        notes: notes.trim() || null,
      });
      await queryClient.invalidateQueries({ queryKey: queryKeys.parts });
      toast.success("Позиция создана");
      onDone(created.id);
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Не удалось создать позицию",
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="flex flex-col gap-4 rounded-[var(--radius-md)] border border-[var(--color-border)] p-4">
      <Input
        label="Наименование"
        required
        value={name}
        onChange={(event) => setName(event.target.value)}
      />
      <div className="grid gap-3 sm:grid-cols-2">
        <Input
          label="Артикул"
          required
          value={sku}
          onChange={(event) => setSku(event.target.value)}
        />
        <Input
          label="Категория"
          required
          value={category}
          onChange={(event) => setCategory(event.target.value)}
        />
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <Input
          label="Единица"
          value={unit}
          onChange={(event) => setUnit(event.target.value)}
        />
        <Input
          label="Минимальный остаток"
          inputMode="numeric"
          value={minQuantity}
          onChange={(event) => setMinQuantity(event.target.value)}
        />
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <Input
          label="Закупочная цена, ₽"
          required
          inputMode="decimal"
          value={purchasePrice}
          onChange={(event) => setPurchasePrice(event.target.value)}
        />
        <Input
          label="Цена продажи, ₽"
          required
          inputMode="decimal"
          value={salePrice}
          onChange={(event) => setSalePrice(event.target.value)}
        />
      </div>
      <Textarea
        label="Примечание"
        rows={2}
        value={notes}
        onChange={(event) => setNotes(event.target.value)}
        error={error ?? undefined}
      />
      <div className="flex justify-end gap-2">
        <Button variant="secondary" onClick={() => onDone()} disabled={saving}>
          Отмена
        </Button>
        <Button loading={saving} onClick={submit}>
          Создать позицию
        </Button>
      </div>
    </div>
  );
}
