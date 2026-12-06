import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { listAllActiveParts } from "../../api/inventory";
import type { Part } from "../../api/types";
import { PageHeader } from "../../components/layout/PageHeader";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Spinner,
} from "../../components/ui";
import { formatMoney } from "../../lib/format";
import { queryKeys } from "../../lib/queryKeys";
import { useMe } from "../auth/useMe";
import { PartForm } from "./PartForm";

const PAGE_SIZE = 20;

function belowMinimum(part: Part): boolean {
  return (
    part.min_quantity !== null &&
    part.quantity_on_hand < part.min_quantity
  );
}

export function InventoryPage() {
  const { data: user } = useMe();
  const [search, setSearch] = useState("");
  const [onlyBelow, setOnlyBelow] = useState(false);
  const [page, setPage] = useState(1);
  const [formOpen, setFormOpen] = useState(false);

  useEffect(() => {
    setPage(1);
  }, [search, onlyBelow]);

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: [...queryKeys.parts, "active"],
    queryFn: listAllActiveParts,
  });

  const canCreate = user?.role === "director";
  const canSeePurchase = user?.role !== "master";
  const query = search.trim().toLowerCase();
  const filtered = (data ?? []).filter((part) => {
    if (onlyBelow && !belowMinimum(part)) {
      return false;
    }
    if (!query) {
      return true;
    }
    return (
      part.name.toLowerCase().includes(query) ||
      part.sku.toLowerCase().includes(query)
    );
  });
  const pages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const currentPage = Math.min(page, pages);
  const shown = filtered.slice(
    (currentPage - 1) * PAGE_SIZE,
    currentPage * PAGE_SIZE,
  );

  return (
    <div>
      <PageHeader
        title="Склад"
        description="Каталог запчастей, остатки и движения."
        actions={
          canCreate ? (
            <Button onClick={() => setFormOpen(true)}>Создать позицию</Button>
          ) : undefined
        }
      />

      {canCreate && formOpen ? (
        <Card>
          <PartForm
            onDone={() => {
              setFormOpen(false);
              void refetch();
            }}
          />
        </Card>
      ) : null}

      <Card
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Поиск по названию или артикулу"
              aria-label="Поиск запчастей"
              className="h-9 w-full max-w-xs rounded-[var(--radius-md)] border border-[var(--color-border-strong)] bg-[var(--color-surface)] px-3 text-sm outline-none focus:border-[var(--color-primary)] md:w-72"
            />
            <label className="flex items-center gap-2 text-[13px] text-[var(--color-muted)]">
              <input
                type="checkbox"
                checked={onlyBelow}
                onChange={(event) => setOnlyBelow(event.target.checked)}
              />
              Ниже минимума
            </label>
          </div>
        }
      >
        {isLoading ? (
          <Spinner />
        ) : isError || !data ? (
          <ErrorState
            message={error instanceof Error ? error.message : "Ошибка загрузки"}
            onRetry={() => void refetch()}
          />
        ) : shown.length === 0 ? (
          <EmptyState
            title={
              filtered.length === 0 && (query || onlyBelow)
                ? "Ничего не найдено"
                : "Позиций пока нет"
            }
            description={
              canCreate
                ? "Создайте первую позицию каталога и оформите поступление."
                : "Когда руководитель добавит запчасти, они появятся здесь."
            }
            action={
              canCreate ? (
                <Button onClick={() => setFormOpen(true)}>
                  Создать позицию
                </Button>
              ) : undefined
            }
          />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="table-cards table-inventory w-full min-w-[760px] text-left text-sm">
                <thead className="border-b border-[var(--color-border)] text-[13px] text-[var(--color-muted)]">
                  <tr>
                    <th className="py-2 pr-4 font-medium">Наименование</th>
                    <th className="py-2 pr-4 font-medium">Артикул</th>
                    <th className="py-2 pr-4 font-medium">Категория</th>
                    <th className="py-2 pr-4 font-medium">Остаток</th>
                    <th className="py-2 pr-4 font-medium">Мин.</th>
                    <th className="py-2 pr-4 font-medium">Цена продажи</th>
                    {canSeePurchase ? (
                      <th className="py-2 font-medium">Закупка</th>
                    ) : null}
                  </tr>
                </thead>
                <tbody>
                  {shown.map((part) => (
                    <tr
                      key={part.id}
                      className="border-b border-[var(--color-border)] last:border-0"
                    >
                      <td className="py-3 pr-4">
                        <Link
                          to={`/inventory/${part.id}`}
                          className="font-medium text-[var(--color-primary)] hover:underline"
                        >
                          {part.name}
                        </Link>
                      </td>
                      <td className="py-3 pr-4 text-[var(--color-muted)]">
                        {part.sku}
                      </td>
                      <td className="py-3 pr-4">{part.category}</td>
                      <td className="py-3 pr-4">
                        {part.quantity_on_hand} {part.unit}
                        {belowMinimum(part) ? (
                          <span className="ml-2">
                            <Badge tone="danger">ниже минимума</Badge>
                          </span>
                        ) : null}
                      </td>
                      <td className="py-3 pr-4 text-[var(--color-muted)]">
                        {part.min_quantity ?? "—"}
                      </td>
                      <td className="py-3 pr-4">
                        {formatMoney(part.sale_price)}
                      </td>
                      {canSeePurchase ? (
                        <td className="py-3">
                          {part.purchase_price
                            ? formatMoney(part.purchase_price)
                            : "—"}
                        </td>
                      ) : null}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="mt-4 flex flex-wrap items-center justify-between gap-2 text-sm text-[var(--color-muted)]">
              <span>
                Всего: {filtered.length} · страница {currentPage} из {pages}
              </span>
              <div className="flex gap-2">
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={currentPage <= 1}
                  onClick={() => setPage((value) => Math.max(1, value - 1))}
                >
                  Назад
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={currentPage >= pages}
                  onClick={() =>
                    setPage((value) => Math.min(pages, value + 1))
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
