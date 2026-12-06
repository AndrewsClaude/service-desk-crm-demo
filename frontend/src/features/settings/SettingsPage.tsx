import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { changePassword, logout } from "../../api/auth";
import { ApiError } from "../../api/client";
import {
  Button,
  Card,
  Input,
  Spinner,
  useToast,
} from "../../components/ui";
import { PageHeader } from "../../components/layout/PageHeader";
import { ROLE_LABELS } from "../../lib/permissions";
import { useMe } from "../auth/useMe";

export function SettingsPage() {
  const { data: user, isLoading } = useMe();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const toast = useToast();
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [repeatPassword, setRepeatPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const submit = async () => {
    if (!currentPassword) {
      setError("Введите текущий пароль");
      return;
    }
    if (newPassword.length < 8) {
      setError("Новый пароль должен содержать минимум 8 символов");
      return;
    }
    if (newPassword !== repeatPassword) {
      setError("Новый пароль и повтор не совпадают");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await changePassword(currentPassword, newPassword);
      await logout();
      queryClient.clear();
      toast.success("Пароль изменён. Войдите заново.");
      navigate("/login", { replace: true });
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Не удалось изменить пароль",
      );
    } finally {
      setSaving(false);
    }
  };

  if (isLoading || !user) {
    return <Spinner />;
  }

  return (
    <div>
      <PageHeader
        title="Настройки"
        description="Профиль сотрудника и смена пароля."
      />

      <div className="grid gap-4 xl:grid-cols-2">
        <Card title="Профиль">
          <dl className="grid gap-3 text-sm">
            <div className="flex flex-wrap justify-between gap-2">
              <dt className="text-[var(--color-muted)]">Имя</dt>
              <dd className="font-medium">{user.full_name}</dd>
            </div>
            <div className="flex flex-wrap justify-between gap-2">
              <dt className="text-[var(--color-muted)]">Логин</dt>
              <dd className="font-medium font-mono">{user.username}</dd>
            </div>
            <div className="flex flex-wrap justify-between gap-2">
              <dt className="text-[var(--color-muted)]">Роль</dt>
              <dd className="font-medium">{ROLE_LABELS[user.role]}</dd>
            </div>
            {user.specialization ? (
              <div className="flex flex-wrap justify-between gap-2">
                <dt className="text-[var(--color-muted)]">Специализация</dt>
                <dd className="font-medium">{user.specialization}</dd>
              </div>
            ) : null}
          </dl>
        </Card>

        <Card title="Смена пароля">
          <form
            className="flex flex-col gap-4"
            noValidate
            onSubmit={(event) => {
              event.preventDefault();
              void submit();
            }}
          >
            <Input
              label="Текущий пароль"
              type="password"
              autoComplete="current-password"
              value={currentPassword}
              onChange={(event) => setCurrentPassword(event.target.value)}
            />
            <Input
              label="Новый пароль"
              type="password"
              autoComplete="new-password"
              hint="Минимум 8 символов"
              value={newPassword}
              onChange={(event) => setNewPassword(event.target.value)}
            />
            <Input
              label="Повторите новый пароль"
              type="password"
              autoComplete="new-password"
              value={repeatPassword}
              onChange={(event) => setRepeatPassword(event.target.value)}
            />
            {error ? (
              <p role="alert" className="text-sm text-[var(--color-danger)]">
                {error}
              </p>
            ) : null}
            <div className="flex justify-end">
              <Button type="submit" loading={saving}>
                Изменить пароль
              </Button>
            </div>
          </form>
        </Card>
      </div>

      <Card className="mt-4" title="О приложении">
        <dl className="grid gap-3 text-sm">
          <div className="flex flex-wrap justify-between gap-2">
            <dt className="text-[var(--color-muted)]">Версия</dt>
            <dd className="font-medium">0.1.0</dd>
          </div>
          <div className="flex flex-wrap justify-between gap-2">
            <dt className="text-[var(--color-muted)]">Документация</dt>
            <dd className="flex gap-3">
              <a
                className="font-medium text-[var(--color-primary)] hover:underline"
                href="/README.md"
                target="_blank"
                rel="noreferrer"
              >
                README
              </a>
              <a
                className="font-medium text-[var(--color-primary)] hover:underline"
                href="/USER_GUIDE.md"
                target="_blank"
                rel="noreferrer"
              >
                Руководство пользователя
              </a>
            </dd>
          </div>
        </dl>
        <p className="mt-3 text-[13px] text-[var(--color-muted)]">
          Это демонстрационное приложение. Данные предназначены для показа
          сценариев и могут быть заменены при повторном развёртывании.
        </p>
      </Card>
    </div>
  );
}
