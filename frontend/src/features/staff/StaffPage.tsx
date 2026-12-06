import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { ApiError } from "../../api/client";
import { deactivateUser, listUsers } from "../../api/users";
import {
  Badge,
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  Modal,
  Spinner,
  useToast,
} from "../../components/ui";
import { PageHeader } from "../../components/layout/PageHeader";
import { queryKeys } from "../../lib/queryKeys";
import { ROLE_LABELS } from "../../lib/permissions";
import type { User } from "../../api/types";
import { StaffForm } from "./StaffForm";
import { ResetPasswordDialog } from "./ResetPasswordDialog";

export function StaffPage() {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [formUser, setFormUser] = useState<User | null | "new">(null);
  const [deactivating, setDeactivating] = useState<User | null>(null);
  const [deactivateSaving, setDeactivateSaving] = useState(false);
  const [resetting, setResetting] = useState<User | null>(null);

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: queryKeys.users,
    queryFn: () => listUsers(),
  });

  const invalidate = async () => {
    await queryClient.invalidateQueries({ queryKey: queryKeys.users });
    await queryClient.invalidateQueries({ queryKey: queryKeys.masters });
  };

  const confirmDeactivate = async () => {
    if (!deactivating) return;
    setDeactivateSaving(true);
    try {
      await deactivateUser(deactivating.id);
      toast.success("Сотрудник деактивирован");
      setDeactivating(null);
      await invalidate();
    } catch (caught) {
      toast.error(
        caught instanceof ApiError
          ? caught.message
          : "Не удалось деактивировать сотрудника",
      );
    } finally {
      setDeactivateSaving(false);
    }
  };

  const openForm = formUser !== null;

  return (
    <div>
      <PageHeader
        title="Сотрудники"
        description="Учётные записи, роли и доступ сотрудников."
        actions={<Button onClick={() => setFormUser("new")}>Добавить сотрудника</Button>}
      />

      <Card>
        {isLoading ? (
          <Spinner />
        ) : isError ? (
          <ErrorState
            message={error instanceof Error ? error.message : "Ошибка загрузки"}
            onRetry={() => void refetch()}
          />
        ) : !data || data.items.length === 0 ? (
          <EmptyState
            title="Сотрудников пока нет"
            action={<Button onClick={() => setFormUser("new")}>Добавить сотрудника</Button>}
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="table-cards table-staff w-full min-w-[720px] text-left text-sm">
              <thead className="text-[12px] uppercase tracking-wide text-[var(--color-muted)]">
                <tr>
                  <th className="px-2 py-2">Имя</th>
                  <th className="px-2 py-2">Роль</th>
                  <th className="px-2 py-2">Логин</th>
                  <th className="px-2 py-2">Специализация</th>
                  <th className="px-2 py-2">Статус</th>
                  <th className="px-2 py-2" />
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--color-border)]">
                {data.items.map((user) => (
                  <tr key={user.id}>
                    <td className="px-2 py-2 font-medium">{user.full_name}</td>
                    <td className="px-2 py-2">{ROLE_LABELS[user.role]}</td>
                    <td className="px-2 py-2 font-mono text-[13px]">{user.username}</td>
                    <td className="px-2 py-2 text-[var(--color-muted)]">
                      {user.specialization || "—"}
                    </td>
                    <td className="px-2 py-2">
                      <Badge tone={user.is_active ? "success" : "neutral"}>
                        {user.is_active ? "Активен" : "Неактивен"}
                      </Badge>
                    </td>
                    <td className="px-2 py-2">
                      <div className="flex flex-wrap justify-end gap-1.5">
                        <Button size="sm" variant="ghost" onClick={() => setFormUser(user)}>
                          Изменить
                        </Button>
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => setResetting(user)}
                        >
                          Сбросить пароль
                        </Button>
                        {user.is_active ? (
                          <Button
                            size="sm"
                            variant="danger"
                            onClick={() => setDeactivating(user)}
                          >
                            Деактивировать
                          </Button>
                        ) : null}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Modal
        open={openForm}
        title={formUser === "new" ? "Новый сотрудник" : "Редактирование сотрудника"}
        onClose={() => setFormUser(null)}
      >
        <StaffForm
          user={typeof formUser === "object" && formUser !== null ? formUser : undefined}
          onDone={() => {
            setFormUser(null);
            void invalidate();
            toast.success("Сотрудник сохранён");
          }}
          onCancel={() => setFormUser(null)}
        />
      </Modal>

      <ResetPasswordDialog
        open={Boolean(resetting)}
        user={resetting}
        onClose={() => setResetting(null)}
        onDone={() => void invalidate()}
      />

      <ConfirmDialog
        open={Boolean(deactivating)}
        title="Деактивировать сотрудника?"
        description={`${deactivating?.full_name ?? ""} не сможет войти в систему. История и прежние заявки сохранятся.`}
        confirmLabel="Деактивировать"
        loading={deactivateSaving}
        onConfirm={() => void confirmDeactivate()}
        onClose={() => setDeactivating(null)}
      />
    </div>
  );
}
