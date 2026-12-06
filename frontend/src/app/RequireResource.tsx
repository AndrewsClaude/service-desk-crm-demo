import type { ReactNode } from "react";
import { Link } from "react-router-dom";

import { Card, Spinner } from "../components/ui";
import { useMe } from "../features/auth/useMe";
import { can } from "../lib/permissions";
import type { Resource } from "../lib/permissions";

export function RequireResource({
  resource,
  children,
}: {
  resource: Resource;
  children: ReactNode;
}) {
  const { data, isLoading } = useMe();

  if (isLoading) {
    return <Spinner />;
  }

  if (!can(data?.role, resource)) {
    return (
      <Card title="Нет доступа">
        <p className="text-sm text-[var(--color-muted)]">
          У вашей роли нет прав на этот раздел. Если это ошибка, обратитесь к руководителю.
        </p>
        <Link
          to="/"
          className="mt-4 inline-block text-sm font-medium text-[var(--color-primary)] hover:underline"
        >
          На главную
        </Link>
      </Card>
    );
  }

  return <>{children}</>;
}
