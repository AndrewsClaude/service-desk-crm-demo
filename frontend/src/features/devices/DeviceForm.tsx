import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { createDevice, updateDevice } from "../../api/devices";
import { ApiError } from "../../api/client";
import {
  DEVICE_TYPE_LABELS,
  type Device,
  type DeviceType,
} from "../../api/types";
import {
  Button,
  Input,
  Modal,
  Select,
  Textarea,
  useToast,
} from "../../components/ui";
import { fieldErrors } from "../../lib/formErrors";
import { queryKeys } from "../../lib/queryKeys";

const schema = z.object({
  type: z.enum(["smartphone", "laptop", "tablet", "desktop"]),
  brand: z.string().trim().min(1, "Введите бренд"),
  model: z.string().trim().min(1, "Введите модель"),
  serial_number: z.string().max(100, "Не больше 100 символов"),
  notes: z.string().max(2000, "Не больше 2000 символов"),
});

type Values = z.infer<typeof schema>;

interface DeviceFormProps {
  open: boolean;
  clientId: number;
  device?: Device | null;
  onClose: () => void;
}

const EMPTY: Values = {
  type: "laptop",
  brand: "",
  model: "",
  serial_number: "",
  notes: "",
};

export function DeviceForm({ open, clientId, device, onClose }: DeviceFormProps) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [saving, setSaving] = useState(false);
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    setError,
    formState: { errors },
  } = useForm<Values>({ resolver: zodResolver(schema), defaultValues: EMPTY });

  useEffect(() => {
    if (!open) {
      return;
    }
    reset(
      device
        ? {
            type: device.type,
            brand: device.brand,
            model: device.model,
            serial_number: device.serial_number ?? "",
            notes: device.notes ?? "",
          }
        : EMPTY,
    );
    setServerError(null);
  }, [open, device, reset]);

  const onSubmit = handleSubmit(async (values) => {
    setSaving(true);
    setServerError(null);
    try {
      const body = {
        type: values.type as DeviceType,
        brand: values.brand,
        model: values.model,
        serial_number: values.serial_number || null,
        notes: values.notes || null,
      };
      if (device) {
        await updateDevice(device.id, body);
      } else {
        await createDevice({ client_id: clientId, ...body });
      }
      await queryClient.invalidateQueries({ queryKey: queryKeys.clientDevices(clientId) });
      await queryClient.invalidateQueries({ queryKey: queryKeys.client(clientId) });
      await queryClient.invalidateQueries({ queryKey: queryKeys.devices });
      if (device) {
        await queryClient.invalidateQueries({ queryKey: queryKeys.device(device.id) });
      }
      toast.success(device ? "Устройство обновлено" : "Устройство добавлено");
      reset(EMPTY);
      onClose();
    } catch (error) {
      const fields = fieldErrors(error);
      if (fields.type) {
        setError("type", { message: fields.type });
      }
      if (fields.brand) {
        setError("brand", { message: fields.brand });
      }
      if (fields.model) {
        setError("model", { message: fields.model });
      }
      if (fields.serial_number) {
        setError("serial_number", { message: fields.serial_number });
      }
      if (fields.notes) {
        setError("notes", { message: fields.notes });
      }
      if (!Object.keys(fields).length) {
        setServerError(
          error instanceof ApiError ? error.message : "Не удалось сохранить устройство",
        );
      }
    } finally {
      setSaving(false);
    }
  });

  return (
    <Modal
      open={open}
      title={device ? "Изменить устройство" : "Новое устройство"}
      onClose={onClose}
    >
      <form className="flex flex-col gap-4" onSubmit={onSubmit} noValidate>
        <Select label="Тип устройства" required {...register("type")} error={errors.type?.message}>
          {(Object.keys(DEVICE_TYPE_LABELS) as DeviceType[]).map((type) => (
            <option key={type} value={type}>
              {DEVICE_TYPE_LABELS[type]}
            </option>
          ))}
        </Select>
        <Input
          label="Бренд"
          required
          {...register("brand")}
          error={errors.brand?.message}
        />
        <Input
          label="Модель"
          required
          {...register("model")}
          error={errors.model?.message}
        />
        <Input
          label="Серийный номер"
          {...register("serial_number")}
          error={errors.serial_number?.message}
        />
        <Textarea
          label="Примечания"
          rows={3}
          {...register("notes")}
          error={errors.notes?.message}
        />
        {serverError ? (
          <p role="alert" className="text-sm text-[var(--color-danger)]">
            {serverError}
          </p>
        ) : null}
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            Отмена
          </Button>
          <Button type="submit" loading={saving}>
            {device ? "Сохранить" : "Добавить"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
