import { useState } from "react";

import { ApiError } from "../../api/client";
import { createUser, updateUser, type UserInput } from "../../api/users";
import { Button, Input, Select } from "../../components/ui";
import type { Role, User } from "../../api/types";
import { ROLE_LABELS } from "../../lib/permissions";

interface StaffFormProps {
  user?: User;
  onDone: () => void;
  onCancel: () => void;
}

export function StaffForm({ user, onDone, onCancel }: StaffFormProps) {
  const [fullName, setFullName] = useState(user?.full_name ?? "");
  const [username, setUsername] = useState(user?.username ?? "");
  const [email, setEmail] = useState(user?.email ?? "");
  const [role, setRole] = useState<Role>(user?.role ?? "master");
  const [specialization, setSpecialization] = useState(
    user?.specialization ?? "",
  );
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const submit = async () => {
    if (!fullName.trim()) {
      setError("Укажите имя сотрудника");
      return;
    }
    if (!user && !username.trim()) {
      setError("Укажите логин");
      return;
    }
    if (!user && password.length < 8) {
      setError("Пароль должен содержать минимум 8 символов");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const input: UserInput = {
        full_name: fullName.trim(),
        username: username.trim(),
        email: email.trim() || null,
        role,
        specialization: specialization.trim() || null,
      };
      if (user) {
        await updateUser(user.id, { ...input, is_active: user.is_active });
      } else {
        await createUser({ ...input, password });
      }
      onDone();
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Не удалось сохранить сотрудника",
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="flex flex-col gap-4">
      <Input
        label="Имя"
        required
        value={fullName}
        onChange={(event) => setFullName(event.target.value)}
      />
      <div className="grid gap-3 sm:grid-cols-2">
        <Input
          label="Логин"
          required={!user}
          disabled={Boolean(user)}
          autoComplete="off"
          value={username}
          onChange={(event) => setUsername(event.target.value)}
        />
        <Select
          label="Роль"
          value={role}
          onChange={(event) => setRole(event.target.value as Role)}
        >
          {(["director", "manager", "master"] as const).map((value) => (
            <option key={value} value={value}>
              {ROLE_LABELS[value]}
            </option>
          ))}
        </Select>
      </div>
      <Input
        label="E-mail"
        type="email"
        value={email}
        onChange={(event) => setEmail(event.target.value)}
      />
      <Input
        label="Специализация"
        value={specialization}
        onChange={(event) => setSpecialization(event.target.value)}
      />
      {!user ? (
        <Input
          label="Пароль"
          type="password"
          autoComplete="new-password"
          required
          hint="Минимум 8 символов"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
        />
      ) : null}
      {error ? (
        <p role="alert" className="text-sm text-[var(--color-danger)]">
          {error}
        </p>
      ) : null}
      <div className="flex justify-end gap-2">
        <Button variant="secondary" onClick={onCancel} disabled={saving}>
          Отмена
        </Button>
        <Button loading={saving} onClick={submit}>
          {user ? "Сохранить" : "Создать сотрудника"}
        </Button>
      </div>
    </div>
  );
}
