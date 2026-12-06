import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import { getPart } from "../../api/inventory";
import { PageHeader } from "../../components/layout/PageHeader";
import {
  Badge,
  Button,
  Card,
  ErrorState,
  Spinner,
} from "../../components/ui";
import { formatMoney } from "../../lib/format";
import { queryKeys } from "../../lib/queryKeys";
import { useMe } from "../auth/useMe";
import { MovementsTable } from "./MovementsTable";
import { ReceiptForm } from "./ReceiptForm";

export function PartCardPage() {
  const { id } = useParams();
  const partId = Number(id);
  const { data: user } = useMe();
  const [formOpen, setFormOpen] = useState(false);

  const { data: part, isLoading, isError, error, refetch } = useQuery({
    queryKey: queryKeys.part(partId),
    queryFn: () => getPart(partId),
    enabled: Number.isFinite(partId),
  });

  if (isLoading) {
    return <Spinner />;
  }
  if (isError || !part) {
    return (
      <ErrorState
        message={error instanceof Error ? error.message : "Позиция не найдена"}
        onRetry={() => void refetch()}
      />
    );
  }

  const canReceive = user?.role === "director";
  const canSeePurchase = user?.role !== "master";
  const below =
    part.min_quantity !== null &&
    part.quantity_on_hand < part.min_quantity;

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={part.name}
        description={`Артикул ${part.sku}`}
        actions={
          <div className="flex items-center gap-2">
            <Badge tone={part.is_active ? "success" : "neutral"}>
              {part.is_active ? "Активна" : "Снята с учёта"}
            </Badge>
            <Link
              to="/inventory"
              className="text-sm text-[var(--color-primary)] hover:underline"
            >
              К складу
            </Link>
          </div>
        }
      />

      <Card
        title="Позиция"
        actions={
          canReceive ? (
            <Button size="sm" onClick={() => setFormOpen(true)}>
              Оформить поступление
            </Button>
          ) : undefined
        }
      >
        <dl className="grid gap-3 text-sm sm:grid-cols-2">
          <div>
            <dt className="text-[var(--color-muted)]">Категория</dt>
            <dd className="mt-0.5 font-medium">{part.category}</dd>
          </div>
          <div>
            <dt className="text-[var(--color-muted)]">Единица</dt>
            <dd className="mt-0.5 font-medium">{part.unit}</dd>
          </div>
          <div>
            <dt className="text-[var(--color-muted)]">Остаток</dt>
            <dd className="mt-0.5 font-medium">
              {part.quantity_on_hand}
              {below ? (
                <span className="ml-2">
                  <Badge tone="danger">ниже минимума</Badge>
                </span>
              ) : null}
            </dd>
          </div>
          <div>
            <dt className="text-[var(--color-muted)]">Минимум</dt>
            <dd className="mt-0.5 font-medium">
              {part.min_quantity ?? "—"}
            </dd>
          </div>
          <div>
            <dt className="text-[var(--color-muted)]">Цена продажи</dt>
            <dd className="mt-0.5 font-medium">
              {formatMoney(part.sale_price)}
            </dd>
          </div>
          {canSeePurchase ? (
            <div>
              <dt className="text-[var(--color-muted)]">Закупка</dt>
              <dd className="mt-0.5 font-medium">
                {part.purchase_price
                  ? formatMoney(part.purchase_price)
                  : "—"}
              </dd>
            </div>
          ) : null}
          {part.notes ? (
            <div className="sm:col-span-2">
              <dt className="text-[var(--color-muted)]">Примечание</dt>
              <dd className="mt-0.5 whitespace-pre-wrap">{part.notes}</dd>
            </div>
          ) : null}
        </dl>
      </Card>

      {canReceive && formOpen ? (
        <Card>
          <ReceiptForm
            part={part}
            onDone={() => {
              setFormOpen(false);
              void refetch();
            }}
          />
        </Card>
      ) : null}

      <Card title="История движений">
        <MovementsTable partId={part.id} />
      </Card>
    </div>
  );
}
