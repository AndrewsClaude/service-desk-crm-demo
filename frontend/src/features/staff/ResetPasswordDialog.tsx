import { useEffect, useState } from "react";

import { ApiError } from "../../api/client";
import { resetPassword } from "../../api/users";
import { Button, Input, Modal } from "../../components/ui";
import type { User } from "../../api/types";

interface ResetPasswordDialogProps {
  open: boolean;
  user: User | null;
  onClose: () => void;
  onDone: () => void;
}

function generatePassword(): string {
  const alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789!@#$%";
  const bytes = new Uint8Array(14);
  crypto.getRandomValues(bytes);
  return Array.from(bytes, (byte) => alphabet[byte % alphabet.length]).join("");
}

export function ResetPasswordDialog({
  open,
  user,
  onClose,
  onDone,
}: ResetPasswordDialogProps) {
  const [password, setPassword] = useState("");
  const [shownPassword, setShownPassword] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open) {
      setPassword("");
      setShownPassword(null);
      setError(null);
      setSaving(false);
    }
  }, [open]);

  const reset = async () => {
    if (!user) return;
    const nextPassword = password || generatePassword();
    setPassword(nextPassword);
    setSaving(true);
    setError(null);
    try {
      await resetPassword(user.id, nextPassword);
      setShownPassword(nextPassword);
      onDone();
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Не удалось сбросить пароль",
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal open={open} title="Сброс пароля" onClose={onClose}>
      {!user ? null : shownPassword ? (
        <div className="flex flex-col gap-4">
          <p className="text-sm text-[var(--color-muted)]">
            Новый пароль для {user.full_name}. Он показывается только сейчас.
          </p>
          <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-muted)] p-3">
            <code className="break-all text-sm font-medium text-[var(--color-text)]">
              {shownPassword}
            </code>
          </div>
          <p className="text-[13px] text-[var(--color-muted)]">
            Передайте пароль сотруднику. Все его сессии уже завершены.
          </p>
          <div className="flex justify-end">
            <Button onClick={onClose}>Готово</Button>
          </div>
        </div>
      ) : (
        <div className="flex flex-col gap-4">
          <p className="text-sm text-[var(--color-muted)]">
            Пароль сотрудника {user.full_name} будет заменён, а все его сессии
            завершены.
          </p>
          <Input
            label="Новый пароль"
            type="text"
            hint="Оставьте пустым, чтобы сгенерировать автоматически"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
          {error ? (
            <p role="alert" className="text-sm text-[var(--color-danger)]">
              {error}
            </p>
          ) : null}
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={onClose} disabled={saving}>
              Отмена
            </Button>
            <Button variant="danger" loading={saving} onClick={reset}>
              Сбросить пароль
            </Button>
          </div>
        </div>
      )}
    </Modal>
  );
}
