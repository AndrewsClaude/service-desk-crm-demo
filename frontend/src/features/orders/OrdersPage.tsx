import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import { listOrders } from "../../api/orders";
import type { OrderStatus } from "../../api/types";
import { listMasters } from "../../api/users";
import { PageHeader } from "../../components/layout/PageHeader";
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  Spinner,
} from "../../components/ui";
import { can } from "../../lib/permissions";
import { queryKeys } from "../../lib/queryKeys";
import { useDebouncedValue } from "../../lib/useDebouncedValue";
import { useMe } from "../auth/useMe";
import { OrderFilters } from "./components/OrderFilters";
import { OrdersTable } from "./components/OrdersTable";

const PAGE_SIZE = 20;

export function OrdersPage() {
  const navigate = useNavigate();
  const { data: user } = useMe();
  const canCreate = can(user?.role, "orders_create");
  const [params, setParams] = useSearchParams();
  const q = params.get("q") ?? "";
  const status = (params.get("status") ?? "") as OrderStatus | "";
  const masterId = params.get("master_id") ?? "";
  const page = Math.max(1, Number(params.get("page") ?? "1") || 1);

  const [search, setSearch] = useState(q);
  const debounced = useDebouncedValue(search);
  const initialized = useRef(false);

  useEffect(() => {
    if (!initialized.current) {
      initialized.current = true;
      return;
    }
    setParams(
      (current) => {
        const next = new URLSearchParams(current);
        if (debounced.trim()) {
          next.set("q", debounced.trim());
        } else {
          next.delete("q");
        }
        next.delete("page");
        return next;
      },
      { replace: true },
    );
  }, [debounced, setParams]);

  const { data: masters = [] } = useQuery({
    queryKey: queryKeys.masters,
    queryFn: listMasters,
  });

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: [...queryKeys.orders, q, status, masterId, page],
    queryFn: () =>
      listOrders({
        q,
        status,
        masterId: masterId ? Number(masterId) : undefined,
        page,
        pageSize: PAGE_SIZE,
      }),
  });

  const pages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1;

  const updateParams = (updates: Record<string, string>) => {
    setParams((current) => {
      const next = new URLSearchParams(current);
      for (const [key, value] of Object.entries(updates)) {
        if (value) {
          next.set(key, value);
        } else {
          next.delete(key);
        }
      }
      next.delete("page");
      return next;
    });
  };

  return (
    <div>
      <PageHeader
        title="Заявки"
        description="Ремонты, мастера и статусы."
        actions={
          canCreate ? (
            <Button onClick={() => navigate("/orders/new")}>Создать заявку</Button>
          ) : undefined
        }
      />

      <Card>
        <div className="mb-4">
          <OrderFilters
            status={status}
            masterId={masterId}
            search={search}
            masters={masters}
            onStatusChange={(value) => updateParams({ status: value })}
            onMasterChange={(value) => updateParams({ master_id: value })}
            onSearchChange={setSearch}
          />
        </div>

        {isLoading ? (
          <Spinner />
        ) : isError ? (
          <ErrorState
            message={error instanceof Error ? error.message : "Ошибка загрузки"}
            onRetry={() => void refetch()}
          />
        ) : !data || data.items.length === 0 ? (
          <EmptyState
            title="Заявок пока нет"
            description={
              canCreate
                ? "Создайте первую заявку, чтобы принять устройство в ремонт."
                : "Вам ещё не назначены заявки."
            }
            action={
              canCreate ? (
                <Button onClick={() => navigate("/orders/new")}>
                  Создать заявку
                </Button>
              ) : undefined
            }
          />
        ) : (
          <>
            <OrdersTable items={data.items} />
            <div className="mt-4 flex items-center justify-between gap-3 text-sm text-[var(--color-muted)]">
              <span>
                Всего: {data.total} · Страница {page} из {pages}
              </span>
              <div className="flex gap-2">
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={page <= 1}
                  onClick={() =>
                    updateParams({ page: String(page - 1) })
                  }
                >
                  Назад
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={page >= pages}
                  onClick={() =>
                    updateParams({ page: String(page + 1) })
                  }
                >
                  Вперёд
                </Button>
              </div>
            </div>
          </>
        )}
      </Card>
    </div>
  );
}
