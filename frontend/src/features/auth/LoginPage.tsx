import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useNavigate, useSearchParams } from "react-router-dom";
import { z } from "zod";

import { apiFetch, ApiError } from "../../api/client";
import type { User } from "../../api/types";
import { Button, Card, Input } from "../../components/ui";
import { queryKeys } from "../../lib/queryKeys";

const schema = z.object({
  username: z.string().min(1, "Введите логин"),
  password: z.string().min(1, "Введите пароль"),
});

type FormValues = z.infer<typeof schema>;

export function LoginPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [searchParams] = useSearchParams();
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({ resolver: zodResolver(schema) });

  const next = searchParams.get("next");
  const target = next && next.startsWith("/") && !next.startsWith("//") ? next : "/";

  const onSubmit = handleSubmit(async (values) => {
    setServerError(null);
    try {
      const data = await apiFetch<{ user: User }>("/auth/login", {
        method: "POST",
        body: values,
      });
      queryClient.setQueryData(queryKeys.me, data.user);
      navigate(target, { replace: true });
    } catch (error) {
      setServerError(
        error instanceof ApiError ? error.message : "Не удалось войти. Попробуйте ещё раз.",
      );
    }
  });

  return (
    <div className="flex min-h-screen items-center justify-center bg-[var(--color-bg)] px-4">
      <div className="w-full max-w-sm">
        <div className="mb-6 flex items-center gap-2">
          <span className="flex h-8 w-8 items-center justify-center rounded-[var(--radius-md)] bg-[var(--color-primary)] text-sm font-semibold text-white">
            SD
          </span>
          <span className="text-base font-semibold text-[var(--color-text)]">ServiceDesk CRM</span>
        </div>

        <Card title="Вход" description="Введите логин и пароль сотрудника.">
          <form className="flex flex-col gap-4" onSubmit={onSubmit} noValidate>
            <Input
              label="Логин"
              autoFocus
              autoComplete="username"
              {...register("username")}
              error={errors.username?.message}
            />
            <Input
              label="Пароль"
              type="password"
              autoComplete="current-password"
              {...register("password")}
              error={errors.password?.message}
            />
            {serverError ? (
              <p
                role="alert"
                className="rounded-[var(--radius-md)] bg-[var(--color-danger-bg)] px-3 py-2 text-sm text-[var(--color-danger)]"
              >
                {serverError}
              </p>
            ) : null}
            <Button type="submit" loading={isSubmitting}>
              Войти
            </Button>
          </form>
        </Card>

        <p className="mt-4 text-center text-[12px] text-[var(--color-muted)]">
          Демонстрационные учётные записи: director, manager, master
        </p>
      </div>
    </div>
  );
}
