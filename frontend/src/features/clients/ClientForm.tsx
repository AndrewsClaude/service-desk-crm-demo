import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { checkDuplicate, createClient, updateClient } from "../../api/clients";
import { ApiError } from "../../api/client";
import type { Client, ClientDuplicateMatch, ClientListItem } from "../../api/types";
import {
  Button,
  ConfirmDialog,
  Input,
  Modal,
  Textarea,
  useToast,
} from "../../components/ui";
import { fieldErrors } from "../../lib/formErrors";
import { queryKeys } from "../../lib/queryKeys";

const schema = z.object({
  full_name: z.string().trim().min(1, "Введите имя"),
  phone: z.string().trim().min(1, "Введите телефон"),
  email: z
    .string()
    .trim()
    .refine((value) => value === "" || /.+@.+\..+/.test(value), "Неверный e-mail"),
  note: z.string().max(2000, "Не больше 2000 символов"),
});

type Values = z.infer<typeof schema>;

interface ClientFormProps {
  open: boolean;
  client?: Client | null;
  onClose: () => void;
  onSaved?: (client: ClientListItem) => void;
}

const EMPTY: Values = { full_name: "", phone: "", email: "", note: "" };

export function ClientForm({ open, client, onClose, onSaved }: ClientFormProps) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [saving, setSaving] = useState(false);
  const [serverError, setServerError] = useState<string | null>(null);
  const [duplicates, setDuplicates] = useState<ClientDuplicateMatch[] | null>(null);
  const [pending, setPending] = useState<Values | null>(null);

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
      client
        ? {
            full_name: client.full_name,
            phone: client.phone,
            email: client.email ?? "",
            note: client.note ?? "",
          }
        : EMPTY,
    );
    setServerError(null);
    setDuplicates(null);
    setPending(null);
  }, [open, client, reset]);

  async function save(values: Values) {
    setSaving(true);
    setServerError(null);
    try {
      const body = {
        full_name: values.full_name,
        phone: values.phone,
        email: values.email || null,
        note: values.note || null,
      };
      const saved = client
        ? await updateClient(client.id, body)
        : await createClient(body);
      await queryClient.invalidateQueries({ queryKey: queryKeys.clients });
      if (client) {
        await queryClient.invalidateQueries({
          queryKey: queryKeys.client(client.id),
        });
        await queryClient.invalidateQueries({
          queryKey: queryKeys.clientDevices(client.id),
        });
      }
      toast.success(client ? "Клиент обновлён" : "Клиент создан");
      onSaved?.(saved);
      reset(EMPTY);
      onClose();
    } catch (error) {
      const fields = fieldErrors(error);
      if (fields.full_name) {
        setError("full_name", { message: fields.full_name });
      }
      if (fields.phone) {
        setError("phone", { message: fields.phone });
      }
      if (fields.email) {
        setError("email", { message: fields.email });
      }
      if (fields.note) {
        setError("note", { message: fields.note });
      }
      if (!Object.keys(fields).length) {
        setServerError(
          error instanceof ApiError ? error.message : "Не удалось сохранить клиента",
        );
      }
    } finally {
      setSaving(false);
    }
  }

  const onSubmit = handleSubmit(async (values) => {
    if (client) {
      await save(values);
      return;
    }
    setSaving(true);
    setServerError(null);
    try {
      const duplicate = await checkDuplicate(values.phone).catch(() => null);
      if (duplicate?.duplicate) {
        setDuplicates(duplicate.clients);
        setPending(values);
        return;
      }
      await save(values);
    } finally {
      setSaving(false);
    }
  });

  const confirmCreate = async () => {
    if (!pending) {
      return;
    }
    await save(pending);
    setDuplicates(null);
    setPending(null);
  };

  return (
    <>
      <Modal
        open={open}
        title={client ? "Изменить клиента" : "Новый клиент"}
        onClose={onClose}
      >
        <form className="flex flex-col gap-4" onSubmit={onSubmit} noValidate>
          <Input
            label="Имя и фамилия"
            required
            {...register("full_name")}
            error={errors.full_name?.message}
          />
          <Input
            label="Телефон"
            required
            placeholder="+7 (999) 123-45-67"
            {...register("phone")}
            error={errors.phone?.message}
          />
          <Input
            label="E-mail"
            type="email"
            {...register("email")}
            error={errors.email?.message}
          />
          <Textarea
            label="Заметка"
            rows={3}
            {...register("note")}
            error={errors.note?.message}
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
              {client ? "Сохранить" : "Создать"}
            </Button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={duplicates !== null}
        title="Похоже, клиент уже есть"
        description={`Клиент с таким телефоном уже есть: ${(duplicates ?? [])
          .map((item) => item.full_name)
          .join(", ")}. Продолжить?`}
        confirmLabel="Продолжить"
        cancelLabel="Отмена"
        danger={false}
        loading={saving}
        onConfirm={confirmCreate}
        onClose={() => {
          setDuplicates(null);
          setPending(null);
        }}
      />
    </>
  );
}
